#!/usr/bin/env python3
"""Diagnose sector ownership in extracted production RTL, not full peripherals."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    block = (ROOT / 'tests/reference/sector_handshake_original.svh').read_text()
    output = ROOT / 'build/sector-handshake-audit'
    output.mkdir(parents=True, exist_ok=True)
    wrapper = '''module sector_under_test(input clk_sys,input [1:0] sd_rd,
input ioctl_download_req,pico_ioctl_complete_ack,input [7:0] ioctl_index_sys,
input [15:0] ioctl_id_req,output reg [1:0] sd_sector_request,sd_ack);
reg [1:0] old_sd_rd,old_pico_ioctl_complete_ack;
initial begin sd_sector_request=0;sd_ack=0;old_sd_rd=0;old_pico_ioctl_complete_ack=0;end
'''
    (output / 'production-sector-block.sv').write_text(wrapper + block + '\nendmodule\n')
    executable = output / 'test.vvp'
    subprocess.run(['iverilog', '-g2012', '-s', 'tb_sector_handshake_audit', '-o', str(executable),
                    str(output / 'production-sector-block.sv'),
                    str(ROOT / 'tests/tb_sector_handshake_audit.sv')], check=True)
    result = subprocess.run(['vvp', str(executable)], capture_output=True, text=True, timeout=10)
    (output / 'audit.log').write_text(result.stdout + result.stderr)
    if result.returncode:
        raise SystemExit(result.stdout + result.stderr)
    core = (ROOT / 'src/fpga/core/core_top.sv').read_text()
    start = core.index('wire [1:0] sd_sector_request;')
    end = core.index('\n/*always_comb begin', start)
    wiring = core[start:end].replace('wire [1:0] sd_sector_request;', '')
    integrated = '''module sector_integrated(input clk_sys,guest_reset_n,
input [1:0] sd_rd,input ioctl_download_req,input [15:0] ioctl_id_req,
input pico_ioctl_complete_ack,input [7:0] ioctl_index_sys,
output wire [1:0] sd_sector_request,sd_ack);
'''
    (output / 'production-sector-wiring.sv').write_text(integrated + wiring + '\nendmodule\n')
    fixture = (ROOT / 'tests/tb_sector_request_port.sv').read_text().replace(
        'sector_request_port dut(', 'sector_integrated dut(')
    (output / 'integrated-fixture.sv').write_text(fixture)
    repaired = output / 'repaired.vvp'
    subprocess.run(['iverilog', '-g2012', '-s', 'tb_sector_request_port', '-o', str(repaired),
                    str(ROOT / 'src/fpga/core/sector_request_port.sv'),
                    str(output / 'production-sector-wiring.sv'),
                    str(output / 'integrated-fixture.sv')], check=True)
    fixed = subprocess.run(['vvp', str(repaired)], capture_output=True, text=True, timeout=10)
    (output / 'repair.log').write_text(fixed.stdout + fixed.stderr)
    if fixed.returncode or 'PASS sector ownership:' not in fixed.stdout:
        raise SystemExit(fixed.stdout + fixed.stderr)
    record = {'classification': 'pre-repair defects reproduced; repaired production wiring passes; not full peripheral qualification',
              'sourceBlockSHA256': hashlib.sha256(block.encode()).hexdigest(),
              'scope': 'extracted core sector-request/ack block; controller requests injected; no complete disk or APF models',
              'output': result.stdout.strip(), 'repair': fixed.stdout.strip(),
              'productionWiringSHA256': hashlib.sha256(wiring.encode()).hexdigest()}
    (output / 'results.json').write_text(json.dumps(record, indent=2) + '\n')
    print(result.stdout.strip())
    print(fixed.stdout.strip())


if __name__ == '__main__':
    main()

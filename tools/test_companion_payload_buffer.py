#!/usr/bin/env python3
"""Actual template BRAM with new isolated payload ownership controller."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'build/companion-payload-test';out.mkdir(parents=True,exist_ok=True)
 common=(ROOT/'src/fpga/apf/common.v').read_text();a=common.index('module bram_block_dp #(');b=common.index('endmodule',a)+len('endmodule')
 ram=out/'actual-bram.v';ram.write_text(common[a:b]+'\n')
 sources=['src/fpga/core/companion_payload_buffer.sv','src/fpga/apf/common.v','tests/tb_companion_payload_buffer.sv','tools/test_companion_payload_buffer.py']
 exe=out/'test.vvp';subprocess.run(['iverilog','-g2012','-s','tb_companion_payload_buffer','-o',str(exe),sources[0],str(ram),sources[2]],cwd=ROOT,check=True)
 run=subprocess.run(['vvp',str(exe)],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if run.returncode or 'PASS payload' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 evidence={'state':'passed','result':run.stdout.strip(),'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in sources},'extractedRAMSHA256':hashlib.sha256(ram.read_bytes()).hexdigest(),'qualification':'Isolated new payload controller with actual template registered dual-clock BRAM; ideal clocks/explicit command inputs. No real command FSM/mailbox arbitration/status crossing/MMIO/idle binding, resource packing, timing or Pocket qualification. Test base0x60000000 is synthetic, not an allocated production companion window.'}
 p=ROOT/'research/companion/catalog-reader/payload-buffer-results.json';p.write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout.strip())
if __name__=='__main__':main()

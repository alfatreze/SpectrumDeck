#!/usr/bin/env python3
"""Source PAD FSM via declaration adapter; serial packets, not injected words."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from prepare_apf_pad_sim import adapt
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--type-negative',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('companion-real-pad-negative' if args.type_negative else 'companion-real-pad-test');out.mkdir(parents=True,exist_ok=True)
 receiver=out/'io_pad_controller-sim.v';receiver.write_text(adapt((ROOT/'src/fpga/apf/io_pad_controller.v').read_text()))
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/'tests/tb_companion_real_pad.sv').read_bytes())
 text=(ROOT/'src/fpga/core/companion_diagnostic_pad.sv').read_text()
 if args.type_negative:
  anchor='sampled_key<=payload;';assert text.count(anchor)==1;text=text.replace(anchor,"sampled_key<={16'b0,payload[15:0]};")
 crossing=out/'pad-at-run.sv';crossing.write_text(text)
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_real_pad','-o',str(out/'test.vvp'),str(fixture),str(receiver),str(crossing),'src/fpga/core/cdc_mailbox.sv','src/fpga/apf/common.v'],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],cwd=out,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.type_negative:assert run.returncode and 'typed PAD snapshot tore' in run.stdout,run.stdout
 else:assert not run.returncode and 'PASS real PAD FSM' in run.stdout,run.stdout
 names=['src/fpga/apf/io_pad_controller.v','src/fpga/apf/common.v','src/fpga/core/cdc_mailbox.sv','src/fpga/core/companion_diagnostic_pad.sv','tests/tb_companion_real_pad.sv','tools/prepare_apf_pad_sim.py','tools/test_companion_real_pad.py']
 record={'state':'expected-counterexample' if args.type_negative else 'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.sv','.log']},'qualification':'Actual APF PAD FSM/timing actions via exact-reversible declaration-only simulator adapter, modeled serial host returns12words, no FSM/controller/CDC payload seed. Free-running rx_timeout/auto_poll/heartbeat counters and queues explicitly seeded0 as finite FPGA binary power-up model; full1048576-cycle startup retained. Ideal unequal clocks/pullup/onebitrate/two packets, not vendor startup/powerup mapping/alltiming/Pocket/Pico/input policy/fulltop proof.'}
 (ROOT/'research/companion/diagnostic-target'/('real-pad-negative-results.json' if args.type_negative else 'real-pad-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()

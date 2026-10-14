#!/usr/bin/env python3
"""Original APF SPI receive/transmit/first-use proof, with modeled serial host."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from prepare_apf_bridge_sim import adapt
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--early-sample-poison',action='store_true');p.add_argument('--late-sample-negative',action='store_true');a=p.parse_args();assert not(a.early_sample_poison and a.late_sample_negative)
 suffix='late-negative' if a.late_sample_negative else 'early-poison' if a.early_sample_poison else 'test'
 out=ROOT/'build'/('companion-real-bridge-'+suffix);out.mkdir(exist_ok=False)
 source=ROOT/'src/fpga/apf/io_bridge_peripheral.v';(out/'bridge-at-run.v').write_text(adapt(source.read_text()));fixture=ROOT/'tests/tb_companion_real_bridge.sv';(out/'fixture-at-run.sv').write_bytes(fixture.read_bytes())
 flags=['-DLATE_SAMPLE_POISON'] if a.late_sample_negative else ['-DEARLY_SAMPLE_POISON'] if a.early_sample_poison else []
 r=subprocess.run(['iverilog','-g2012',*flags,'-s','tb_companion_real_bridge','-o',str(out/'test.vvp'),str(out/'fixture-at-run.sv'),str(out/'bridge-at-run.v'),'src/fpga/apf/common.v'],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr);assert not r.returncode,r.stderr
 r=subprocess.run(['vvp','-n',str(out/'test.vvp')],capture_output=True,text=True,timeout=20);(out/'run.log').write_text(r.stdout+r.stderr)
 if a.late_sample_negative:assert r.returncode and ('serial write scoreboard' in r.stdout or 'missing serial write' in r.stdout),r.stdout
 else:assert not r.returncode and 'PASS real SPI' in r.stdout,r.stdout
 record={'state':'expected-counterexample' if a.late_sample_negative else 'passed','result':r.stdout,'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [source,fixture,ROOT/'src/fpga/apf/common.v',ROOT/'tools/prepare_apf_bridge_sim.py',Path(__file__)]},'generatedSHA256':{f.name:sha(f) for f in out.iterdir() if f.suffix in ['.v','.sv','.log']},'limits':'Original APF logic via reversible net/driver declarations, actual serial receive/transmit/FSM. Ideal14ns bridge clock, three modeled serial periods42/70/126ns and seven launch offsets, no state acquisition seed. Read response model delays12bridgecycles, no actual SystemFPGA/electrical/metastability/board/physical I/O or full core qualification.'}
 (ROOT/'research/companion/diagnostic-target'/('real-bridge-'+suffix+'-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(r.stdout)
if __name__=='__main__':main()

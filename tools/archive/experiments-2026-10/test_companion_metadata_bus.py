#!/usr/bin/env python3
import argparse,hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--held-negative',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('companion-metadata-bus-negative' if args.held_negative else 'companion-metadata-bus-test');out.mkdir(parents=True,exist_ok=True)
 names=['src/fpga/diagnostic/companion_catalog_metadata_bus.sv','tests/tb_companion_metadata_bus.sv','src/companion/diagnostic_metadata.h','tools/test_companion_metadata_bus.py']
 header=(ROOT/names[2]).read_text()
 for key,value in {'FLAGS':0,'EPOCH':4,'SIZE_LO':8,'SIZE_HI':12,'ABI':16,'VERSION':1}.items():assert re.search(r'#define SD_METADATA_'+key+r' '+str(value)+r'u\b',header)
 candidate=out/'bus-at-run.sv';text=(ROOT/names[0]).read_text()
 if args.held_negative:
  anchor='selected && mem_valid && !held';assert text.count(anchor)==1;text=text.replace(anchor,'selected && mem_valid')
 candidate.write_text(text)
 fixture=out/'fixture-at-run.sv';fixture.write_bytes((ROOT/names[1]).read_bytes())
 run=subprocess.run(['iverilog','-g2012','-s','tb_companion_metadata_bus','-o',str(out/'test.vvp'),str(candidate),str(fixture)],capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run(['vvp','-n',str(out/'test.vvp')],capture_output=True,text=True,timeout=10);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.held_negative:assert run.returncode and 'metadata bus address 04' in run.stdout,run.stdout
 else:assert not run.returncode and 'PASS metadata bus' in run.stdout,run.stdout
 record={'state':'expected-counterexample' if args.held_negative else 'passed','result':run.stdout,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in (candidate,fixture,out/'compile.log',out/'run.log')},'limits':'Signal-level CPU-style transactions, C ABI numeric constants verified; not actual Pico/C/APF/metadata-acquisition composition or physical top/MMIO allocation/device proof.'}
 (ROOT/'research/companion/diagnostic-target'/('metadata-bus-negative-results.json' if args.held_negative else 'metadata-bus-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout)
if __name__=='__main__':main()

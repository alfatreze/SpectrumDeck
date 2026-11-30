#!/usr/bin/env python3
import argparse,hashlib,json,subprocess
from pathlib import Path
from test_catalog_reader import synthetic
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--rearm-negative',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('diagnostic-metadata-loop-negative' if args.rearm_negative else 'diagnostic-metadata-loop-test');out.mkdir(parents=True,exist_ok=True)
 for n in (0,1):(out/f'catalog{n}.bin').write_bytes(synthetic(n))
 names=['src/companion/diagnostic_metadata.c','src/companion/diagnostic_metadata.h','src/companion/diagnostic_metadata_recovery.c','src/companion/diagnostic_metadata_recovery.h','src/companion/diagnostic_application.c','src/companion/catalog_transport.c','src/companion/catalog_reader.c','tests/diagnostic_metadata_loop_probe.c','tools/test_diagnostic_metadata_loop.py','tools/test_catalog_reader.py','tools/catalog.py','src/companion/diagnostic_application.h','src/companion/catalog_transport.h','src/companion/catalog_reader.h','src/companion/diagnostic_transport.h','src/companion/diagnostic_transport_registers.h','src/companion/diagnostic_loop.h','src/companion/diagnostic_catalog_registers.h','src/companion/diagnostic_presentation_registers.h']
 fixture=out/'fixture-at-run.c';fixture.write_bytes((ROOT/names[7]).read_bytes())
 candidate=out/'loop-at-run.c';text=(ROOT/'src/companion/diagnostic_metadata_catalog_loop.c').read_text()
 if args.rearm_negative:
  anchor='loop->input.armed=false;loop->input.previous=0;';assert text.count(anchor)==1;text=text.replace(anchor,'/* deliberately omit rearm */')
 names += [f'src/companion/{n}.{ext}' for n in ['diagnostic_metadata_catalog_loop','diagnostic_catalog_loop','diagnostic_titles','diagnostic_input','diagnostic_presentation'] for ext in ['c','h']]
 candidate.write_text(text)
 cmd=['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',names[0],str(candidate),names[2],*names[4:7],*[f'src/companion/{n}.c' for n in ['diagnostic_catalog_loop','diagnostic_titles','diagnostic_input','diagnostic_presentation']],str(fixture),'-o',str(out/'probe')]
 run=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr);assert not run.returncode,run.stderr
 run=subprocess.run([str(out/'probe'),str(out/'catalog1.bin'),str(out/'catalog0.bin')],cwd=ROOT,capture_output=True,text=True,timeout=30);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.rearm_negative:assert run.returncode and 'SD_DIAG_INPUT_LOAD' in run.stderr,run.stdout+run.stderr
 else:assert not run.returncode and 'PASS metadata-aware catalog loop' in run.stdout,run.stdout+run.stderr
 stack={}
 if not args.rearm_negative:
  for name in (names[0],names[2]):
   obj=out/(Path(name).stem+'.o')
   subprocess.run(['/opt/homebrew/opt/llvm/bin/clang','--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-Os','-fstack-usage','-Isrc/companion','-c',name,'-o',str(obj)],cwd=ROOT,check=True)
   stack[name]=obj.with_suffix('.su').read_text()
 record={'state':'expected-counterexample' if args.rearm_negative else 'passed','result':run.stdout+run.stderr,'sourceSHA256':{n:sha(ROOT/n) for n in names},'generatedSHA256':{p.name:sha(p) for p in (fixture,candidate,out/'compile.log',out/'run.log',out/'catalog0.bin',out/'catalog1.bin')},'rv32StackUsage':stack,'limits':'Host ASan/UBSan real parser/application/coordinator, modeled latched metadata bank/transport. RV32I source compilation only; no native Pico/APF/metadata bus/whole UI/physical top/device or deadline qualification.'}
 (ROOT/'research/companion/diagnostic-target'/('metadata-loop-negative-results.json' if args.rearm_negative else 'metadata-loop-results.json')).write_text(json.dumps(record,indent=2)+'\n');print(run.stdout+run.stderr)
if __name__=='__main__':main()

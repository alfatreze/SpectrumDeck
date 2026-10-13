#!/usr/bin/env python3
"""Sanitized incremental ABI2 loop with actual parser/coordinator and bank model."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--coverage-negative',action='store_true');args=p.parse_args()
 out=ROOT/'build'/('diagnostic-catalog-loop-negative' if args.coverage_negative else 'diagnostic-catalog-loop-test');out.mkdir(parents=True,exist_ok=True)
 sources=['diagnostic_catalog_loop','diagnostic_loop','diagnostic_titles','diagnostic_input','diagnostic_application','diagnostic_presentation','catalog_transport','catalog_reader']
 paths=[f'src/companion/{n}.{ext}' for n in sources for ext in ['c','h']]+['src/companion/diagnostic_catalog_registers.h','src/companion/diagnostic_presentation_registers.h','src/companion/diagnostic_transport.h','tests/diagnostic_catalog_loop_probe.c','tools/test_diagnostic_catalog_loop.py']
 text=(ROOT/paths[0]).read_text()
 if args.coverage_negative:
  anchor='loop->have_submitted=true;loop->next_word=0;'
  assert text.count(anchor)==1;text=text.replace(anchor,'loop->have_submitted=true;')
 generated=out/'loop-at-run.c';generated.write_text(text)
 fixture=out/'fixture-at-run.c';fixture.write_bytes((ROOT/'tests/diagnostic_catalog_loop_probe.c').read_bytes())
 command=['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',str(generated),*[f'src/companion/{n}.c' for n in sources[1:]],str(fixture),'-o',str(out/'probe')]
 run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 run=subprocess.run([str(out/'probe')],cwd=ROOT,capture_output=True,text=True);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.coverage_negative:
  if not run.returncode or 'b->coverage' not in run.stderr:raise SystemExit('Coverage negative missed: '+run.stdout+run.stderr)
 elif run.returncode:raise SystemExit(run.stdout+run.stderr)
 subprocess.run(['/opt/homebrew/opt/llvm/bin/clang','--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-Os','-fstack-usage','-Isrc/companion','-c',paths[0],'-o',str(out/'loop.o')],cwd=ROOT,check=True)
 sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
 evidence={'state':'expected-counterexample' if args.coverage_negative else 'passed','result':run.stdout+run.stderr,'sourceSHA256':{n:sha(ROOT/n) for n in paths},'generatedSHA256':{n:sha(out/n) for n in ['loop-at-run.c','fixture-at-run.c','compile.log','run.log']},'rv32StackUsage':(out/'loop.su').read_text(),'qualification':'Host ASan/UBSan actual input/application/parser/coordinator with modeled ABI2 bank and transport, seeded READY policy pages. One title word per step; <=6 UI transactions excludes parser/transport. Conversion is bounded but not incremental. No native CPU/fulltop/device/deadline/physical qualification.'}
 (ROOT/'research/companion/diagnostic-target'/('catalog-loop-negative-results.json' if args.coverage_negative else 'catalog-loop-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print(run.stdout+run.stderr)
if __name__=='__main__':main()

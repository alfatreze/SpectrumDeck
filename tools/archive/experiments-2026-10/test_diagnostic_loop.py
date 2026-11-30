#!/usr/bin/env python3
"""Sanitized bounded UI loop with real application/coordinator and modeled banks."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--input-drain-negative',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('diagnostic-loop-negative' if args.input_drain_negative else 'diagnostic-loop-test');out.mkdir(parents=True,exist_ok=True)
 sources=['src/companion/diagnostic_loop.c','src/companion/diagnostic_loop.h',
  'src/companion/diagnostic_input.c','src/companion/diagnostic_input.h',
  'src/companion/diagnostic_application.c','src/companion/diagnostic_application.h',
  'src/companion/diagnostic_presentation.c','src/companion/diagnostic_presentation.h',
  'src/companion/catalog_transport.c','src/companion/catalog_transport.h',
  'src/companion/catalog_reader.c','src/companion/catalog_reader.h',
  'src/companion/diagnostic_presentation_registers.h','tests/diagnostic_loop_probe.c','tools/test_diagnostic_loop.py']
 fixture=out/'fixture-at-run.c';fixture.write_bytes((ROOT/sources[13]).read_bytes())
 text=(ROOT/sources[0]).read_text()
 if args.input_drain_negative:
  anchor='sd_diagnostic_application_step(loop->application,budget);'
  if text.count(anchor)!=1:raise ValueError('Drain negative anchor drift')
  text=text.replace(anchor,'if(result.input_ok)'+anchor)
 generated=out/'loop-at-run.c';generated.write_text(text)
 c_sources=[str(generated)]+[n for n in sources[1:13] if n.endswith('.c')]
 run=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',*c_sources,str(fixture),'-o',str(out/'probe')],cwd=ROOT,capture_output=True,text=True)
 (out/'compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 run=subprocess.run([str(out/'probe')],cwd=ROOT,capture_output=True,text=True,timeout=60)
 (out/'run.log').write_text(run.stdout+run.stderr)
 if args.input_drain_negative:
  if not run.returncode or '!backend.owned' not in run.stderr:raise SystemExit('Drain counterexample missed: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS diagnostic loop' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 subprocess.run(['/opt/homebrew/opt/llvm/bin/clang','--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-Os','-fstack-usage','-Isrc/companion','-c',sources[0],'-o',str(out/'loop.o')],cwd=ROOT,check=True)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'expected-counterexample' if args.input_drain_negative else 'passed','result':(run.stdout+run.stderr).strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},'fixtureSHA256':sha(fixture),'generatedLoopSHA256':sha(generated),'rv32StackUsage':(out/'loop.su').read_text(),
  'qualification':'Host ASan/UBSan actual application/input/presentation/coordinator/parser code with modeled register backend/transport, seeded terminal states and malformed zero header. UI <=6 bounded transactions per step; application step has its own budgeted backend work and one additional transport service. Coalescing transient progress intentional. No native Pico/raster loop or worst-case deadline/device/physical qualification.'}
 (ROOT/'research/companion/diagnostic-target'/('loop-negative-results.json' if args.input_drain_negative else 'loop-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print((run.stdout+run.stderr).strip())
if __name__=='__main__':main()

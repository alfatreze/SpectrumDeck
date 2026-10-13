#!/usr/bin/env python3
"""Bounded Unicode-to-cell conversion, sanitized scalar oracle and RV32I frames."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--tail-negative',action='store_true');args=parser.parse_args()
 out=ROOT/'build'/('diagnostic-titles-negative' if args.tail_negative else 'diagnostic-titles-test');out.mkdir(parents=True,exist_ok=True)
 sources=['src/companion/diagnostic_titles.c','src/companion/diagnostic_titles.h','src/companion/catalog_reader.h','tests/diagnostic_titles_probe.c','tools/test_diagnostic_titles.py']
 fixture=out/'fixture-at-run.c';fixture.write_bytes((ROOT/sources[3]).read_bytes())
 text=(ROOT/sources[0]).read_text()
 if args.tail_negative:
  anchor='else return false;'
  if text.count(anchor)!=1:raise ValueError('Tail negative anchor drift')
  text=text.replace(anchor,'else return columns>=SD_DIAGNOSTIC_TITLE_COLUMNS;')
 generated=out/'titles-at-run.c';generated.write_text(text)
 run=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',str(generated),str(fixture),'-o',str(out/'probe')],cwd=ROOT,capture_output=True,text=True)
 (out/'compile.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise SystemExit(run.stdout+run.stderr)
 run=subprocess.run([str(out/'probe')],cwd=ROOT,capture_output=True,text=True,timeout=60);(out/'run.log').write_text(run.stdout+run.stderr)
 if args.tail_negative:
  if not run.returncode or '!sd_diagnostic_titles_pack(&page,&out)' not in run.stderr:raise SystemExit('Tail counterexample missed: '+run.stdout+run.stderr)
 elif run.returncode or 'PASS diagnostic titles' not in run.stdout:raise SystemExit(run.stdout+run.stderr)
 subprocess.run(['/opt/homebrew/opt/llvm/bin/clang','--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-ffreestanding','-Os','-fstack-usage','-Isrc/companion','-c',sources[0],'-o',str(out/'titles.o')],cwd=ROOT,check=True)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 evidence={'state':'expected-counterexample' if args.tail_negative else 'passed','result':(run.stdout+run.stderr).strip(),'sourceSHA256':{n:sha(ROOT/n) for n in sources},'fixtureSHA256':sha(fixture),'generatedSHA256':sha(generated),'rv32StackUsage':(out/'titles.su').read_text(),
 'qualification':'Host ASan/UBSan all valid Unicode scalar oracle and bounded full-source validation/truncation/alias checks; RV32I compilation. 191-byte five-row output, no metadata mutation. No pixel rendering/text-bank MMIO/ownership/CDC, linked Pico budget or Pocket qualification. Existing status ABI remains unchanged.'}
 (ROOT/'research/companion/diagnostic-target'/('titles-negative-results.json' if args.tail_negative else 'titles-results.json')).write_text(json.dumps(evidence,indent=2)+'\n');print((run.stdout+run.stderr).strip())
if __name__=='__main__':main()

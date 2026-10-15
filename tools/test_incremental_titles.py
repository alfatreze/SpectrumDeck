#!/usr/bin/env python3
"""Preserved-profile regressions plus sanitized incremental title conversion."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/incremental-titles-complete-test';out.mkdir(exist_ok=False)
 regression=(ROOT/'tests/diagnostic_catalog_loop_probe.c').read_text().replace('int main(void)', 'static void regression_main(void)')
 (out/'loop-regression-at-run.c').write_text(regression)
 cases=[('incremental-scalars',['src/companion/diagnostic_titles.c','tests/incremental_titles_scalar_probe.c']),('titles',['src/companion/diagnostic_titles.c','tests/diagnostic_titles_probe.c']),('incremental',['src/companion/diagnostic_titles.c','tests/incremental_titles_probe.c']),('loop',[*[f'src/companion/{n}.c' for n in ['diagnostic_catalog_loop','diagnostic_loop','diagnostic_titles','diagnostic_input','diagnostic_application','diagnostic_presentation','catalog_transport','catalog_reader']],'tests/incremental_catalog_loop_probe.c'])]
 rows=[]
 for name,files in cases:
  c=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion','-I'+str(out),*files,'-o',str(out/name)],cwd=ROOT,capture_output=True,text=True);(out/f'{name}-compile.log').write_text(c.stdout+c.stderr);assert not c.returncode,c.stderr
  r=subprocess.run([str(out/name)],capture_output=True,text=True,timeout=60);(out/f'{name}-run.log').write_text(r.stdout+r.stderr);assert not r.returncode,r.stdout+r.stderr
  rows.append({'case':name,'result':r.stdout.strip(),'sources':{n:sha(ROOT/n) for n in files}})
 record={'state':'passed-incremental-title-sanitized-regressions','cases':rows,'toolSHA256':sha(Path(__file__)),'sharedScalarFixtureSHA256':sha(ROOT/'tests/diagnostic_titles_probe.c'),'sharedLoopFixtureSHA256':sha(ROOT/'tests/diagnostic_catalog_loop_probe.c'),'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.log','.c']}}
 (ROOT/'research/companion/diagnostic-target/incremental-titles-results.json').write_text(json.dumps(record,indent=2)+'\n');print('\n'.join(r['result'] for r in rows))
if __name__=='__main__':main()

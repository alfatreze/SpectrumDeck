#!/usr/bin/env python3
"""Reject publishing the row count before incremental conversion completes."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=ROOT/'build/incremental-titles-early-publication-negative';out.mkdir(exist_ok=False)
 source=ROOT/'src/companion/diagnostic_titles.c';text=source.read_text()
 old='.rows=page->count,.active=true};\n clear(out);';assert text.count(old)==1
 text=text.replace(old,old+'out->count=page->count;')
 generated=out/'titles-negative.c';generated.write_text(text)
 c=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion',str(generated),'tests/incremental_titles_probe.c','-o',str(out/'probe')],cwd=ROOT,capture_output=True,text=True);(out/'compile.log').write_text(c.stdout+c.stderr);assert not c.returncode,c.stderr
 r=subprocess.run([str(out/'probe')],capture_output=True,text=True);(out/'run.log').write_text(r.stdout+r.stderr);assert r.returncode and 'out.count==0' in r.stderr,r.stdout+r.stderr
 result={'state':'expected-premature-title-publication-counterexample','sourceSHA256':sha(source),'toolSHA256':sha(Path(__file__)),'result':r.stdout+r.stderr,'generatedSHA256':{p.name:sha(p) for p in [generated,out/'compile.log',out/'run.log']}}
 (ROOT/'research/companion/diagnostic-target/incremental-titles-negative-results.json').write_text(json.dumps(result,indent=2)+'\n');print('Expected early-publication guard failed')
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Test actual isolated transformed RAM and correlated-tag consumers."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
from prepare_u765_offset_predicate import transform
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--stale-tag-negative',action='store_true');p.add_argument("--single-response",action="store_true");a=p.parse_args();out=a.output.resolve()
 if out.exists():raise RuntimeError('Preserve existing predicate proof')
 out.mkdir(parents=True);text=transform((ROOT/'src/fpga/core/u765.sv').read_text(),single_response=a.single_response)
 if a.stale_tag_negative:
  old='image_track_offset_response <= {(|image_track_offsets_out), image_track_offsets_out};' if a.single_response else 'image_track_offset_present <= |image_track_offsets_out;'
  new="image_track_offset_response <= {1'b0, image_track_offsets_out};" if a.single_response else 'image_track_offset_present <= 0;'
  assert text.count(old)==1;text=text.replace(old,new)
 (out/'u765.sv').write_text(text)
 with tempfile.TemporaryDirectory(prefix='spectrumdeck-offset-predicate-') as t:
  work=Path(t);paths=[out/'u765.sv',ROOT/'src/fpga/core/track_time_rom.sv',ROOT/'tests/tb_u765_offset_predicate.sv'];logs=[]
  for cmd in [['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_u765_offset_predicate','--Mdir',str(work/'obj'),*[str(x) for x in paths]],[str(work/'obj/Vtb_u765_offset_predicate')]]:
   s=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(s.stdout+s.stderr);(out/'run.log').write_text('\n'.join(logs))
   if s.returncode:
    if a.stale_tag_negative and cmd[0].endswith('/Vtb_u765_offset_predicate') and '%Fatal:' in logs[-1] and 'Offset response data/tag latency mismatch' in logs[-1]:break
    raise RuntimeError(logs[-1])
  else:
   if a.stale_tag_negative:raise RuntimeError('Negative failed to detect stale tag')
   assert 'writes=66560 reads=66560 addresses=1024 reset-read checks=2048' in logs[-1]
 x={'state':'expected-stale-tag-counterexample' if a.stale_tag_negative else 'passed','sourceSHA256':{str(q.relative_to(ROOT)):hashlib.sha256(q.read_bytes()).hexdigest() for q in [ROOT/'src/fpga/core/u765.sv',ROOT/'src/fpga/core/track_time_rom.sv',ROOT/'tests/tb_u765_offset_predicate.sv']},'singleResponse':a.single_response,'transformedSHA256':hashlib.sha256((out/'u765.sv').read_bytes()).hexdigest(),'output':logs[-1],'qualification':'Actual transformed RTL array/write-through/response; internally seeded write controls, initialized-written rows only. No legal DSK/APF/whole-FDC/four-state/power-up/vendor memory or physical timing qualification.'};(out/'results.json').write_text(json.dumps(x,indent=2)+'\n');print(logs[-1])
if __name__=='__main__':main()

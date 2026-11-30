#!/usr/bin/env python3
"""Compare actual header scanner/buffer/ack and predicate controller with poison RAM."""
import argparse,hashlib,json,re,subprocess,tempfile
from pathlib import Path
from prepare_u765_offset_predicate import transform
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--zero-track-negative',action='store_true');p.add_argument('--reject-zero-tracks',action='store_true');p.add_argument('--zero-track-rejection-test',action='store_true');p.add_argument("--single-response",action="store_true");a=p.parse_args();out=a.output.resolve()
 if a.zero_track_rejection_test and not a.reject_zero_tracks:raise RuntimeError('Rejection test requires validated source')
 if a.zero_track_negative and a.reject_zero_tracks:raise RuntimeError('Preserve original negative separately')
 if out.exists():raise RuntimeError('Preserve scanner evidence')
 out.mkdir(parents=True);source=(ROOT/'src/fpga/core/u765.sv').read_text();needle='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers';assert source.count(needle)==1
 named=source.replace(needle,needle.replace('begin\n','begin : fdc_test\n',1));candidate=transform(named,reject_zero_tracks=a.reject_zero_tracks,single_response=a.single_response);candidate=re.sub(r'\bu765\b','u765_candidate',candidate);candidate=re.sub(r'\bu765_dpram\b','u765_candidate_dpram',candidate)
 (out/'u765.sv').write_text(named);(out/'u765_candidate.sv').write_text(candidate)
 with tempfile.TemporaryDirectory(prefix='spectrumdeck-metadata-scan-') as t:
  work=Path(t);logs=[];cmd=['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_u765_metadata_scan','--Mdir',str(work/'obj')]
  if a.zero_track_negative:cmd+=['-GZERO_TRACK_NEGATIVE=1']
  if a.zero_track_rejection_test:cmd+=['-GZERO_TRACK_REJECT=1']
  cmd+=[str(out/'u765.sv'),str(out/'u765_candidate.sv'),str(ROOT/'src/fpga/core/track_time_rom.sv'),str(ROOT/'tests/tb_u765_metadata_scan.sv')]
  for cmd in (cmd,[str(work/'obj/Vtb_u765_metadata_scan')]):
   r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(r.stdout+r.stderr);(out/'run.log').write_text('\n'.join(logs))
   if r.returncode:
    if a.zero_track_negative and cmd[0].endswith('/Vtb_u765_metadata_scan') and 'UNWRITTEN_METADATA_CONSUMED' in logs[-1]:break
    raise RuntimeError(logs[-1])
  else:
   if a.zero_track_negative:raise RuntimeError('Negative missing')
   assert ('PASS zero-track image rejected' if a.zero_track_rejection_test else 'PASS actual scan golden') in logs[-1]
 x={'state':'expected-unwritten-zero-track-counterexample' if a.zero_track_negative else 'passed','singleResponse':a.single_response,'rejectZeroTracks':a.reject_zero_tracks,'rejectionTest':a.zero_track_rejection_test,'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ('src/fpga/core/u765.sv','src/fpga/core/track_time_rom.sv','tests/tb_u765_metadata_scan.sv')},'generatedSHA256':{n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ('u765.sv','u765_candidate.sv')},'output':logs[-1],'qualification':'Actual RTL scanner/dual-port buffer and CE ack shift, externally supplied SD bytes. Initial adversarial table contents only; no scan-state/table writes seeded. Ideal transport, not full DSK/platform/physical memory qualification.'};(out/'results.json').write_text(json.dumps(x,indent=2)+'\n');print(logs[-1])
if __name__=='__main__':main()

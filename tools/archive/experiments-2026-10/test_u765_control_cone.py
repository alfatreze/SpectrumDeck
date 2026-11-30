#!/usr/bin/env python3
"""Paired actual controller proof for isolated maintained byte-count predicate."""
import argparse,hashlib,json,re,subprocess,tempfile,shutil
from pathlib import Path
from prepare_u765_control_cone import transform
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--baseline',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--negative',action='store_true');p.add_argument('--native',action='store_true');p.add_argument('--timeout-negative',action='store_true');p.add_argument('--production-parameters',action='store_true');p.add_argument('--protected-profile',action='store_true');a=p.parse_args()
 out=a.output.resolve();out.mkdir(exist_ok=False,parents=True)
 top='tb_u765_native_control' if a.native else 'tb_u765_control_cone'
 paths=[a.baseline,ROOT/'src/fpga/core/track_time_rom.sv',ROOT/'tests'/(top+'.sv')]
 raw=a.baseline.read_text();candidate=transform(raw)
 if a.timeout_negative:
  anchor="i_timeout_done <= (i_timeout == 20'd1);";assert candidate.count(anchor)==1
  candidate=candidate.replace(anchor,"i_timeout_done <= 1'b0; // deliberate missing expiry update")
 if a.negative:
  anchor="i_bytes_done <= (i_bytes_to_read == 16'd1);";assert candidate.count(anchor)==2
  candidate=candidate.replace(anchor,"i_bytes_done <= 1'b0; // deliberate missing terminal update",1)
 anchor='always @(posedge clk_sys) begin\n\n   //prefix internal CE protected registers'
 def name(s):assert s.count(anchor)==1;return s.replace(anchor,anchor.replace('begin\n','begin : fdc_test\n',1))
 fixture=paths[2].read_text()
 enum_body=re.search(r'typedef enum\s*\{(.*?)\} state_t;',raw,re.S)[1]
 enum_names=[n.strip() for n in re.sub(r'//[^\n]*','',enum_body).split(',') if n.strip()]
 enum_values={n:i for i,n in enumerate(enum_names)}
 if a.native:
  # Work around installed Verilator hierarchical enum-reference width failure
  # in fixture monitors, using values parsed from this exact controller source.
  for n,i in enum_values.items():fixture=re.sub(r'\b(?:dut|candidate)\.'+re.escape(n)+r'\b',"32'd"+str(i),fixture)
 generated={'u765.sv':name(raw),'u765_byte_predicate.sv':re.sub(r'\bu765_dpram\b','u765_byte_predicate_dpram',re.sub(r'\bmodule u765\b','module u765_byte_predicate',name(candidate))),'track_time_rom.sv':paths[1].read_text(),top+'.sv':fixture}
 for n,s in generated.items():(out/n).write_text(s)
 result={'state':'running','negative':a.negative,'timeoutNegative':a.timeout_negative,'productionParameters':a.production_parameters,'protectedProfile':a.protected_profile,'native':a.native,'fixtureEnumValues':enum_values if a.native else {},'sourceSHA256':{str(p):sha(p) for p in paths},'transformSHA256':sha(ROOT/'tools/prepare_u765_control_cone.py'),'runnerSHA256':sha(Path(__file__)),'verilatorSHA256':sha(Path(shutil.which('verilator')).resolve()),'generatedSHA256':{n:sha(out/n) for n in generated},'limits':('Actual paired native controller/scanner/RAM with synthetic finite images and modeled SD transport; no full DSK/APF/physical/device qualification.' if a.native else 'Seeded actual-controller transition matrix plus actual load assignments; binary ideal Verilator, no native DSK acquisition/APF/device/physical timing qualification. No source adoption.')}
 logs=[]
 try:
  with tempfile.TemporaryDirectory(prefix='spectrumdeck-fdc-byte-proof-') as tmp:
   work=Path(tmp)
   for n in generated:shutil.copy2(out/n,work/n)
   commands=[['verilator','--binary','--timing','-Wno-fatal','--top-module',top,'--Mdir',str(work/'obj'),*generated],[str(work/('obj/V'+top))]]
   if a.production_parameters:
    assert a.native
    commands[0][1:1]=['-GCYCLE_PARAM=1800','-GSPEEDLOCK_PARAM=1']
   if a.protected_profile:
    assert a.native and a.production_parameters
    commands[0][1:1]=['-GPROTECTED_PROFILE=1']
   for cmd in commands:
    run=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=120);logs.append(run.stdout+run.stderr);(out/'run.log').write_text('\n'.join(logs))
    if run.returncode:
     if (a.negative and ('Native byte predicate mismatch' if a.native else 'Byte count/predicate mismatch') in logs[-1]) or (a.timeout_negative and ('Native derived state mismatch' in logs[-1] or 'Native golden mismatch' in logs[-1])):result['state']='expected-negative-detected';break
     raise RuntimeError('Controller proof failed')
   else:
    assert not a.negative and not a.timeout_negative and ('PASS native FDC' if a.native else 'PASS actual paired FDC') in logs[-1];result['state']='passed-native-controller-media-fixture' if a.native else 'passed-seeded-controller-transitions'
   if a.native:
    result['mediaSHA256']={}
    for fixture_file in work.glob('media-*.hex'):
     shutil.copy2(fixture_file,out/fixture_file.name);result['mediaSHA256'][fixture_file.name]=sha(out/fixture_file.name)
 except Exception as e:result.update(state='failed',error=str(e));raise
 finally:
  result['output']='\n'.join(logs);(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
 print(result['state']);print(logs[-1][-1200:])
if __name__=='__main__':main()

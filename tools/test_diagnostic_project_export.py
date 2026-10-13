#!/usr/bin/env python3
"""Portable project/package audit; Tcl syntax/guard tests are not TimeQuest."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ep=ROOT/'research/companion/diagnostic-target/project-export-results.json';record=json.loads(ep.read_text());base=ROOT/'build/diagnostic-export-v1';project=base/'project'
 for n,h in record['exportSHA256'].items():assert sha(base/n)==h,n
 assert sha(ROOT/'tools/export_diagnostic_project.py')==record['toolSHA256']
 out=ROOT/'build/diagnostic-export-policy-test';out.mkdir(parents=True,exist_ok=True)
 script='''set globals {};set locations {};set io {};set clocks {};set derived 0;set uncertainty 0
proc set_global_assignment {args} {global globals;lappend globals $args}
proc set_location_assignment {pin args} {global locations;lappend locations [list $pin {*}$args]}
proc set_instance_assignment {args} {global io;lappend io $args}
source diagnostic.qsf
if {[llength $locations]!=224} {error "location count"}
foreach assignment $globals {
 set index [lsearch -exact $assignment -name];set name [lindex $assignment [expr {$index+1}]]
 set value [lindex $assignment [expr {$index+2}]]
 if {$name in {VERILOG_FILE SYSTEMVERILOG_FILE QIP_FILE SDC_FILE}} {
  if {![file isfile $value]} {error "missing project input $value"}
 }
}
proc get_ports {name} {global missing;if {$name eq $missing} {return {}};return [list $name]}
proc get_collection_size {collection} {return [llength $collection]}
proc create_clock {args} {global clocks;lappend clocks $args}
proc derive_pll_clocks {} {global derived;incr derived}
proc derive_clock_uncertainty {} {global uncertainty;incr uncertainty}
set missing [lindex $argv 0]
source diagnostic/analysis_constraints.sdc
if {[llength $clocks]!=3 || $derived!=1 || $uncertainty!=1} {error "clock policy"}
puts "PASS project Tcl syntax/pins/source existence and strict clock policy guards"
'''
 fixture=out/'policy.tcl';fixture.write_text(script)
 logs=[]
 for missing in ['', 'clk_74a']:
  run=subprocess.run(['tclsh',str(fixture),missing],cwd=project,capture_output=True,text=True)
  name='positive.log' if not missing else 'missing-clock-negative.log';(out/name).write_text(run.stdout+run.stderr);logs.append(run.stdout+run.stderr)
  if missing:assert run.returncode and 'Missing diagnostic primary clock port clk_74a' in run.stderr,run.stderr
  else:assert not run.returncode and 'PASS project Tcl' in run.stdout,run.stderr
 core=base/'sd-skeleton/Cores/SpectrumDeck.Diagnostic'
 for name in ['core','data','video','input','interact','audio','variants']:
  doc=json.loads((core/(name+'.json')).read_text());assert list(doc)==[name] and doc[name]['magic']=='APF_VER_1'
 metadata=json.loads((core/'core.json').read_text())['core']['metadata'];assert metadata['author']+'.'+metadata['shortname']==core.name
 for field,limit in [('shortname',31),('description',63),('author',31),('url',63),('version',31)]:assert len(metadata[field])<=limit
 slot=json.loads((core/'data.json').read_text())['data']['data_slots'][0];assert int(slot['id'],0)==record['configuration']['slot'] and slot['deferload'] and slot['parameters']==11 and not slot['required']
 assert not (core/'bitstream.rbf_r').exists() and json.loads((base/'sd-skeleton/NOT_DEPLOYABLE.json').read_text())['do_not_install']
 for n in record['rtl']:
  assert not any(bad in n for bad in ['/T80/','u765','wd1793','tape.sv','sdram.sv','/gs.v'])
 sdc=(project/'diagnostic/analysis_constraints.sdc').read_text()
 for word in ['set_false_path','set_multicycle_path','set_clock_groups','set_input_delay','set_output_delay','read_sdc']:assert word not in sdc
 evidence={'state':'passed-structural-policy-only','exportEvidenceSHA256':sha(ep),'sourceSHA256':{'tools/test_diagnostic_project_export.py':sha(Path(__file__)),'tools/export_diagnostic_project.py':sha(ROOT/'tools/export_diagnostic_project.py')},'generatedSHA256':{p.name:sha(p) for p in out.iterdir() if p.suffix in ['.tcl','.log']},'result':logs[0],'negativeResult':logs[1],'limits':'Plain Tcl mock command syntax/pin/input existence/clock guard plus local JSON structural/namespace/schema bounds audit. Not Quartus import/map/effective TimeQuest collections/clocks/CDC/I/O/APF device/physical qualification.'}
 (ROOT/'research/companion/diagnostic-target/project-export-policy-results.json').write_text(json.dumps(evidence,indent=2)+'\n');print(logs[0]);print('Expected missing-clock guard failure; SD skeleton remains nondeployable')
if __name__=='__main__':main()

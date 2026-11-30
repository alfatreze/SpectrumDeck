#!/usr/bin/env python3
"""Replay frozen full-core APF terminal receipt binding on linked Pico/island."""
import hashlib,json,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/diagnostic-target'
 frozen=json.loads((evidence/'native-fullcore-preparation.json').read_text());candidate=Path(frozen['candidate'])
 assert all(sha(candidate/n)==h for n,h in frozen['sourceSHA256'].items())
 proof=json.loads((evidence/'native-companion-island-results.json').read_text());base=Path(proof['build'])
 assert sha(base/'probe.hex')==proof['generatedSHA256']['probe.hex']
 out=Path(tempfile.mkdtemp(prefix='spectrumdeck-fullcore-bindings-'))
 for n in ['fixture-at-run.sv','loader-at-run.sv','common-at-run.v','catalog.hex','probe.hex']:shutil.copy2(base/n,out/n)
 shutil.copy2(Path(__file__),out/'runner-at-run.py')
 core=(candidate/'src/fpga/core/core_top.sv').read_text()
 a=core.index('wire [31:0] integration_ticket;');b=core.index('// Assumption retained',a)
 receipt=core[a:b]
 for old,new in {'wire [31:0] integration_ticket;wire integration_companion;':'wire integration_terminal;',
  'integration_bridge_reset':'bridge_reset','integration_accept':'actual_accept','integration_companion':'bowner',
  'integration_ticket':'bticket','clk_74a':'bridge','wire integration_host_finished=':'assign host_finished='}.items():receipt=receipt.replace(old,new)
 fixture=(out/'fixture-at-run.sv').read_text()
 fixture=fixture.replace('reg host_finished=0;','wire host_finished;')
 fixture=fixture.replace('host_finished=0;','').replace('host_finished=1;','')
 fixture=fixture.replace('companion_core_bridge_cmd dut(',receipt+'\n companion_native_bridge_cmd dut(.diagnostic_terminal_receipt(integration_terminal),')
 fixture=fixture.replace('.host_finished(host_finished),','.bridge_ticket(bticket),.host_finished(host_finished),')
 (out/'fixture-at-run.sv').write_text(fixture)
 bridge=candidate/'src/fpga/core/companion_native_bridge_cmd.v';shutil.copy2(bridge,out/bridge.name)
 rtl=[n for n in proof['sourceSHA256'] if n.startswith('src/fpga/core/') and n not in ['src/fpga/core/core_top.sv','src/fpga/core/core_bridge_cmd.v']]
 for n in rtl:assert sha(candidate/n)==sha(ROOT/n),n
 cmd=['verilator','--binary','--timing','-Wno-fatal','--top-module','tb_native_companion_cpu','--Mdir',str(out/'obj'),str(out/'fixture-at-run.sv'),str(out/'loader-at-run.sv'),str(out/'common-at-run.v'),str(out/bridge.name),*[str(candidate/n) for n in rtl]]
 c=subprocess.run(cmd,capture_output=True,text=True,timeout=180);(out/'compile.log').write_text(c.stdout+c.stderr);c.check_returncode()
 r=subprocess.run([str(out/'obj/Vtb_native_companion_cpu')],cwd=out,capture_output=True,text=True,timeout=90);(out/'run.log').write_text(r.stdout+r.stderr)
 assert r.returncode==0 and 'PASS linked native/companion/Pico/APF' in r.stdout,r.stdout+r.stderr
 saved=ROOT/'build'/out.name;shutil.copytree(out,saved,ignore=shutil.ignore_patterns('obj'))
 report={'state':'passed','build':str(saved),'output':r.stdout,'preparationSHA256':sha(evidence/'native-fullcore-preparation.json'),'CPUProofSHA256':sha(evidence/'native-companion-island-results.json'),'toolSHA256':sha(Path(__file__)),'sourceSHA256':{n:sha(candidate/n) for n in [*rtl,'src/fpga/core/core_top.sv','src/fpga/core/companion_native_bridge_cmd.v']},'generatedSHA256':{p.name:sha(p) for p in saved.iterdir() if p.is_file()},'limits':'Actual frozen port-only APF derivative and exact extracted tagged terminal receipt on linked Pico/island fixture. Host emits payload before its terminal response; no independent no-late-write physical proof. Not simulation of the whole transformed mixed-language core.'}
 (evidence/'native-fullcore-bindings-results.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout)
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Layer the tested OSD port onto the verified frozen PLL/32KiB export."""
from pathlib import Path
import hashlib,json,shutil,tarfile,tempfile
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 evidence=ROOT/'research/companion/supervisor-osd-port'
 record=evidence/'preparation.json'
 if record.exists():raise RuntimeError('Preserve existing preparation')
 previous=ROOT/'research/companion/supervisor-pll-qip-recovery/preparation.json'
 base=Path(json.loads(previous.read_text())['candidate'])
 manifest=json.loads((base/'build/quartus-input-manifest.json').read_text())
 names=list(manifest['sourceSHA256'])
 for n in names:assert sha(base/n)==manifest['sourceSHA256'][n],n
 results=ROOT/'build/osd-supervisor-test/results.json'
 test=json.loads(results.read_text())
 for n,h in test['sourceSHA256'].items():assert sha(ROOT/n)==h,n
 candidate=Path(tempfile.mkdtemp(prefix='spectrumdeck-supervisor-osd-',dir=ROOT/'build'))
 for n in names:
  d=candidate/n;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(base/n,d)
 core=candidate/'src/fpga/core/core_top.sv'
 s=core.read_bytes().decode();newline='\r\n' if '\r\n' in s else '\n';s=s.replace('\r\n','\n')
 prod=(ROOT/'src/fpga/core/core_top.sv').read_text()
 a=s.index('wire  osd_ram_we=');b=s.index('// MMIO words are banked',a)
 x=prod.index('// CPU-owned registered byte port;');y=prod.index('// MMIO words are banked',x)
 s=s[:a]+prod[x:y]+s[b:]
 old="32'h2xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & pico_mem_valid;"
 assert s.count(old)==1
 s=s.replace(old,"32'h2xxx_xxxx: pico_mem_ready <= ~pico_mem_ready & osd_request & osd_response_ready;")
 old="4'h2: pico_mem_rd = {24'h0, osd_ram_dout};";assert s.count(old)==1
 s=s.replace(old,"4'h2: pico_mem_rd = osd_response_data;")
 assert 'wire clk_pico=clk_supervisor;' in s and '.aw(13)' in s
 core.write_bytes(s.replace('\n',newline).encode())
 n='src/fpga/core/supervisor_osd_port.sv';shutil.copyfile(ROOT/n,candidate/n);names.append(n)
 qsf=candidate/'src/fpga/ap_core.qsf';qsf.write_bytes(qsf.read_bytes()+b'\r\nset_global_assignment -name SYSTEMVERILOG_FILE core/supervisor_osd_port.sv\r\n')
 hashes={n:sha(candidate/n) for n in names}
 changed=[n for n in names if hashes[n]!=manifest['sourceSHA256'].get(n)]
 assert set(changed)=={'src/fpga/core/core_top.sv','src/fpga/ap_core.qsf','src/fpga/core/supervisor_osd_port.sv'}
 manifest['sourceSHA256']=hashes;manifest['candidateChanges'].append('CPU-owned OSD registered byte port, serialized word reads/stores, qualified ready; pixel port/geometry/initializer unchanged')
 (candidate/'build').mkdir(exist_ok=True)
 (candidate/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 archive=ROOT/'build/supervisor-osd-input.tar.gz';assert not archive.exists()
 with tarfile.open(archive,'w:gz') as tf:
  for n in names+['build/quartus-input-manifest.json']:tf.add(candidate/n,arcname=n,recursive=False)
 for n,h in json.loads((base/'build/quartus-input-manifest.json').read_text())['sourceSHA256'].items():assert sha(base/n)==h
 evidence.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(results,evidence/'functional-review.json')
 record.write_text(json.dumps({'state':'prepared-not-mapped','candidate':str(candidate),'archive':str(archive),'archiveSHA256':sha(archive),'previousReviewSHA256':sha(previous),'functionalReviewSHA256':sha(results),'toolSHA256':sha(Path(__file__)),'candidateSourceSHA256':hashes,'changedInputs':changed,'previousInputsUnchanged':True,'mapEstimateMinutes':[15,25],'fitGate':'Review memory geometry/clocks/strict control endpoints before selecting a fit; no timing qualification'},indent=2)+'\n')
 print(json.dumps({'candidate':str(candidate),'verifiedInputs':len(hashes),'changedInputs':changed}))
if __name__=='__main__':main()

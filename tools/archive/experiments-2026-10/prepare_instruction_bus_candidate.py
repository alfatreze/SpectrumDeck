#!/usr/bin/env python3
"""Prepare an isolated split-instruction-bus map candidate, never fit/deploy."""
from pathlib import Path
import hashlib,json,re,shutil,tarfile,tempfile
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    evidence=ROOT/'research/companion/instruction-bus';record=evidence/'preparation.json'
    if record.exists():raise RuntimeError('Preserve earlier candidate preparation')
    proof=json.loads((evidence/'functional-review.json').read_text())
    if proof['state']!='passed-three-golden-fixtures':raise RuntimeError('Golden fixtures incomplete')
    base=Path(json.loads((ROOT/'research/companion/supervisor-osd-port/preparation.json').read_text())['candidate'])
    manifest=json.loads((base/'build/quartus-input-manifest.json').read_text());hashes=manifest['sourceSHA256']
    for n,h in hashes.items():
        if sha(base/n)!=h:raise RuntimeError('Frozen host base changed: '+n)
    wrapper=Path(proof['compiledWrapper'])
    if sha(wrapper)!=proof['compiledWrapperSHA256']:raise RuntimeError('Compiled wrapper changed')
    for n,h in proof['cpuSourceSHA256'].items():
        if sha(base/n)!=h:raise RuntimeError('Golden CPU differs from candidate: '+n)
    disk=ROOT/'research/companion/supervisor-osd-port/audit-recovery/qualified-u765-data.sdc'
    qualification=json.loads((ROOT/'research/companion/supervisor-osd-port/fitted-enabled-review.json').read_text())
    for corner in qualification['stages']['proposed-disk-data'].values():
        if corner['slackNs']['disk-data-setup']<=0 or corner['slackNs']['disk-data-hold']<=0:raise RuntimeError('Disk data gate incomplete')
    candidate=Path(tempfile.mkdtemp(prefix='spectrumdeck-instruction-bus-',dir=ROOT/'build'))
    for n in hashes:
        target=candidate/n;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(base/n,target)
    core=candidate/'src/fpga/core/core_top.sv';s=core.read_bytes().decode();newline='\r\n' if '\r\n' in s else '\n';s=s.replace('\r\n','\n')
    def replace_once(old,new):
        nonlocal s
        if s.count(old)!=1:raise RuntimeError('Core integration anchor changed: '+old)
        s=s.replace(old,new)
    replace_once('T80pa cpu\n(', 'T80pa #(.InstructionBus(1)) cpu\n(')
    replace_once('.DI(cpu_din),', '.DI(cpu_din),\n\t.INSTRUCTION_DI(cpu_instruction_din),')
    replace_once('wire [7:0] cpu_din =', '// Raw fetch/vector bus cannot select ordinary I/O devices.\nwire [7:0] cpu_instruction_din = ~nMREQ ? (tape_dout_en ? tape_dout : ram_dout) : port_ff;\nwire [7:0] cpu_din =')
    core.write_bytes(s.replace('\n',newline).encode())
    text=wrapper.read_text();text=re.sub(r'\bT80pa_instruction_bus\b','T80pa',text)
    target=candidate/'src/fpga/core/T80/T80pa.vhd';old=target.read_bytes();ending='\r\n' if b'\r\n' in old else '\n';target.write_bytes(text.replace('\n',ending).encode())
    constraints=candidate/'src/fpga/core/core_constraints.sdc';old=constraints.read_bytes();ending='\r\n' if b'\r\n' in old else '\n';constraints.write_bytes(old+('\n'+disk.read_text()).replace('\n',ending).encode())
    after={n:sha(candidate/n) for n in hashes};changed=[n for n in hashes if after[n]!=hashes[n]]
    expected={'src/fpga/core/core_top.sv','src/fpga/core/T80/T80pa.vhd','src/fpga/core/core_constraints.sdc'}
    if set(changed)!=expected:raise RuntimeError('Unexpected candidate changes')
    if sha(candidate/'src/fpga/core/T80/T80.vhd')!=hashes['src/fpga/core/T80/T80.vhd']:raise RuntimeError('Rejected reset-gating experiment leaked into candidate')
    manifest['sourceSHA256']=after;manifest['candidateChanges'].append('Separate main raw instruction/vector bus, legacy wrapper default retained; previously qualified u765 data-only pair; no CPU or PSG false-path exception')
    (candidate/'build').mkdir(exist_ok=True);(candidate/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=ROOT/'build/instruction-bus-input.tar.gz'
    if archive.exists():raise RuntimeError('Preserve existing candidate archive')
    with tarfile.open(archive,'w:gz') as t:
        for n in after:t.add(candidate/n,arcname=n)
        t.add(candidate/'build/quartus-input-manifest.json',arcname='build/quartus-input-manifest.json')
    evidence.mkdir(parents=True,exist_ok=True)
    result={'state':'prepared-map-only','candidate':str(candidate),'archive':str(archive),'archiveSHA256':sha(archive),'inputCount':len(after),
            'sourceSHA256':after,'changedInputs':changed,'goldenReviewSHA256':sha(evidence/'functional-review.json'),
            'toolSHA256':sha(Path(__file__)),'qualification':'Immutable diagnostic candidate only; no CPU reset/data exception or PSG false path; no fit/assembly/deployment'}
    record.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['candidate','inputCount','changedInputs']},indent=2))

if __name__=='__main__':main()

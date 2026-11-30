#!/usr/bin/env python3
"""Immutable map-only PSG return candidate from the reviewed fitted inputs."""
from pathlib import Path
import hashlib,json,shutil,tarfile,tempfile
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    e=ROOT/'research/companion/psg-read-return';record=e/'preparation.json'
    if record.exists():raise RuntimeError('Preserve earlier preparation')
    proof=json.loads((e/'functional-review.json').read_text())
    if proof['state']!='passed-real-cpu-sound-cosimulation':raise RuntimeError('CPU/sound proof incomplete')
    base=Path(json.loads((ROOT/'research/companion/instruction-bus/preparation.json').read_text())['candidate'])
    manifest=json.loads((base/'build/quartus-input-manifest.json').read_text());before=manifest['sourceSHA256']
    if len(before)!=204 or any(sha(base/n)!=h for n,h in before.items()):raise RuntimeError('Frozen host base drift')
    if any(before[n]!=h for n,h in proof['sourceSHA256'].items()):raise RuntimeError('Proof source differs from base')
    compiled=Path(proof['compiledSound'])
    if any(sha(compiled/n)!=h for n,h in proof['compiledSoundSHA256'].items()):raise RuntimeError('Compiled prototype drift')
    candidate=Path(tempfile.mkdtemp(prefix='spectrumdeck-psg-read-return-',dir=ROOT/'build'))
    for n in before:
        target=candidate/n;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(base/n,target)
    names={'src/fpga/core/turbosound.sv':'turbosound.sv','src/fpga/core/jt12/jt03.v':'jt03.v','src/fpga/core/jt12/jt12_top.v':'jt12_top.v'}
    for n,name in names.items():
        original=(base/n).read_bytes();ending='\r\n' if b'\r\n' in original else '\n'
        text=(compiled/name).read_text()
        if name=='jt12_top.v':
            if text.count('begin : psg_read_probe')!=1:raise RuntimeError('Probe label changed')
            text=text.replace('begin : psg_read_probe','begin')
            if "else psg_read_return <= psg_dout;" not in text:raise RuntimeError('Stale return leaked into candidate')
        (candidate/n).write_bytes(text.replace('\n',ending).encode())
    core=candidate/'src/fpga/core/core_top.sv';data=core.read_bytes();ending='\r\n' if b'\r\n' in data else '\n'
    text=data.decode().replace('\r\n','\n');anchor='turbosound turbosound\n('
    if text.count(anchor)!=1:raise RuntimeError('Core sound instance changed')
    text=text.replace(anchor,'turbosound #(.PSG_READ_PIPELINE(1)) turbosound\n(')
    core.write_bytes(text.replace('\n',ending).encode())
    after={n:sha(candidate/n) for n in before};changed=[n for n in before if before[n]!=after[n]]
    if set(changed)!=set(names)|{'src/fpga/core/core_top.sv'}:raise RuntimeError('Unexpected candidate changes')
    # The compatibility-only divider default is not a production change.
    assert after['src/fpga/core/jt12/jt12_div.v']==before['src/fpga/core/jt12/jt12_div.v']
    assert after['src/fpga/core/core_constraints.sdc']==before['src/fpga/core/core_constraints.sdc']
    manifest['sourceSHA256']=after;manifest['candidateChanges'].append('Optional source-owned56MHz PSG read-return register; main opts in, FM status bypass and all existing clocks/constraints retained')
    (candidate/'build/quartus-input-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=ROOT/'build/psg-read-return-input.tar.gz'
    if archive.exists():raise RuntimeError('Preserve previous transfer archive')
    with tarfile.open(archive,'w:gz') as t:
        for n in after:t.add(candidate/n,arcname=n)
        t.add(candidate/'build/quartus-input-manifest.json',arcname='build/quartus-input-manifest.json')
    result={'state':'prepared-map-only','candidate':str(candidate),'inputCount':204,'sourceSHA256':after,'changedInputs':changed,
            'archive':str(archive),'archiveSHA256':sha(archive),'functionalReviewSHA256':sha(e/'functional-review.json'),
            'qualification':'Isolated inherited RTL retains its original licenses. PSG return register clocked on existing56MHz PLL; FM status direct. No new exception/CPU cadence/firmware change, fit/assembly or hardware qualification.'}
    record.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ['candidate','changedInputs','archiveSHA256']},indent=2))
if __name__=='__main__':main()

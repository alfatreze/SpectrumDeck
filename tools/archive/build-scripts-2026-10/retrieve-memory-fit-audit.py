import subprocess,json,tarfile,hashlib
from pathlib import Path
root=Path.cwd();remote='/tmp/spectrumdeck-memory32k-20261011.sfj5h898'
common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-o','ConnectTimeout=10']
script='''import pathlib,json,hashlib,tarfile
root=pathlib.Path(ROOT)
m=json.loads((root/'build/quartus-input-manifest.json').read_text())['sourceSHA256']
actual={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in m}
changed={n:{'expected':m[n],'actual':actual[n]} for n in m if actual[n]!=m[n]}
assert set(changed)<= {'src/fpga/ap_core.qsf'}, str(changed)
files=list((root/'build/resource-fit-review/baseline').glob('*/*.rpt'))+list((root/'build/resource-fit-review/strict').glob('*/*.rpt'))+[root/'build/resource-fit-review/status.json']

verified=json.loads(pathlib.Path('/tmp/spectrumdeck-memory-fit-inputs-20261011.json').read_text())
assert actual==verified, 'Frozen fitted inputs differ from verified vector'

hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
r={'root':str(root),'inputSHA256':actual,'changedInputs':changed,'reportSHA256':hashes}
out=root/'build/fit-audit-verification.json';out.write_text(json.dumps(r,indent=2)+'\\n')
archive=root/'build/fit-audit-reports.tar.gz'
with tarfile.open(archive,'w:gz') as tf:
 for p in files+[out]:tf.add(p,arcname=str(p.relative_to(root)),recursive=False)
print(json.dumps({'archive':str(archive),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'bytes':archive.stat().st_size}))
'''.replace('ROOT',repr(remote))
r=json.loads(subprocess.check_output(['ssh',*common,'-p','2222','taualpha@127.0.0.1','python3 -'],input=script,text=True))
archive=root/'build/fit-audit-reports.tar.gz'
subprocess.run(['scp',*common,'-P','2222','taualpha@127.0.0.1:'+r['archive'],str(archive)],check=True)
assert hashlib.sha256(archive.read_bytes()).hexdigest()==r['sha256']
out=root/'research/companion/memory32k/completed-fit-audit';out.mkdir(parents=True,exist_ok=True)
with tarfile.open(archive) as tf:
 for member in tf.getmembers():assert member.isfile() and '..' not in Path(member.name).parts and not Path(member.name).is_absolute()
 tf.extractall(out)
v=json.loads((out/'build/fit-audit-verification.json').read_text())
for n,h in v['reportSHA256'].items():assert hashlib.sha256((out/n).read_bytes()).hexdigest()==h,n
print(json.dumps({'reportsVerified':len(v['reportSHA256']),'inputsChecked':len(v['inputSHA256']),'changed':v['changedInputs'],'archiveBytes':r['bytes']},indent=2))

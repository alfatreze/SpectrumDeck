import subprocess,json,tarfile,hashlib
from pathlib import Path
root=Path.cwd();remote='/tmp/spectrumdeck-memory32k-20261011.sfj5h898';common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes']
script='''import pathlib,json,tarfile,hashlib
root=pathlib.Path(ROOT);out=root/'build/enabled-data-map-review';status=json.loads((out/'status.json').read_text());assert status['state']=='completed'
assert status['unchangedInputs']==len(status['inputHashesBefore'])
assert status['inputHashesBefore']=={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in status['inputHashesBefore']}
a=root/'build/memory-enabled-reports.tar.gz'
with tarfile.open(a,'w:gz') as tf:
 for p in out.rglob('*'):
  if p.is_file():tf.add(p,arcname=str(p.relative_to(out)),recursive=False)
print(json.dumps({'archive':str(a),'sha256':hashlib.sha256(a.read_bytes()).hexdigest()}))
'''.replace('ROOT',repr(remote))
r=json.loads(subprocess.check_output(['ssh',*common,'-p','2222','taualpha@127.0.0.1','python3 -'],input=script,text=True))
a=root/'build/memory-enabled-reports.tar.gz';subprocess.run(['scp',*common,'-P','2222','taualpha@127.0.0.1:'+r['archive'],str(a)],check=True);assert hashlib.sha256(a.read_bytes()).hexdigest()==r['sha256']
out=root/'research/companion/memory32k/completed-enabled';out.mkdir(parents=True,exist_ok=True)
with tarfile.open(a) as tf:
 for m in tf.getmembers():assert m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
 tf.extractall(out)
status=json.loads((out/'status.json').read_text());print(list(status));
for n,h in status['reportSHA256'].items():
 p=out/Path(n).relative_to('build/enabled-data-map-review');assert hashlib.sha256(p.read_bytes()).hexdigest()==h,n
print('All reports verified')

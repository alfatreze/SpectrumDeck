import hashlib,json,subprocess
from pathlib import Path
root=Path.cwd()
assert not (root/'research/companion/supervisor-pll-qip-recovery/map-worker.json').exists(), 'Map already dispatched'
report=json.loads((root/'research/companion/supervisor-pll-qip-recovery/preparation.json').read_text())
archive=root/'build/supervisor-pll-qip-recovery-input.tar.gz'
digest=hashlib.sha256(archive.read_bytes()).hexdigest()
assert digest==report['archiveSHA256']
remote='/tmp/spectrumdeck-supervisor-qip-recovery-map-'+digest[:16]+'.tar.gz'
common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-o','ConnectTimeout=10']
subprocess.run(['scp',*common,'-P','2222',str(archive),'taualpha@127.0.0.1:'+remote],check=True)
script='''import datetime,hashlib,json,pathlib,shutil,subprocess,tarfile,tempfile
archive=pathlib.Path(ARCHIVE)
assert hashlib.sha256(archive.read_bytes()).hexdigest()==DIGEST
assert shutil.disk_usage('/tmp').free>1024**3, 'Less than 1GiB free before map'
for name in ('quartus_map','quartus_fit','quartus_sta'):
 assert subprocess.run(['pgrep','-x',name],stdout=subprocess.DEVNULL).returncode!=0, 'Quartus worker already active'
root=pathlib.Path(tempfile.mkdtemp(prefix='spectrumdeck-supervisor-qip-recovery-map-20261011.',dir='/tmp'))
with tarfile.open(archive) as tf:
 for member in tf.getmembers():
  assert member.isfile() and not pathlib.PurePosixPath(member.name).is_absolute() and '..' not in pathlib.PurePosixPath(member.name).parts
 tf.extractall(root)
manifest=json.loads((root/'build/quartus-input-manifest.json').read_text())
identity={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in manifest['sourceSHA256']}
assert identity==manifest['sourceSHA256'], 'Frozen input hash mismatch'
assert manifest['firmware']['romBytes']==32768 and manifest['firmware']['ramBytes']==32768
(root/'build/verified-inputs.json').write_text(json.dumps(identity,indent=2)+'\\n')
command=['python3',str(root/'tools/run_candidate_flow.py'),'--quartus-bin','/home/taualpha/intelFPGA_lite/25.1std/quartus/bin','--map-only']
log=root/'build/map-worker.log'
with log.open('w') as stream:
 worker=subprocess.Popen(command,cwd=root,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
job={'root':str(root),'pid':worker.pid,'startedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'command':command,'archiveSHA256':DIGEST,'verifiedInputCount':len(identity),'sourceCommit':manifest['upstreamCommit'],'estimateMinutes':[15,25],'scope':'map/post-map only; no fit or assembly','statusPath':'build/quartus/candidate-flow-status.json'}
(root/'build/map-worker.json').write_text(json.dumps(job,indent=2)+'\\n')
print(json.dumps(job))
'''.replace('ARCHIVE',repr(remote)).replace('DIGEST',repr(digest))
result=subprocess.check_output(['ssh',*common,'-p','2222','taualpha@127.0.0.1','python3 -'],input=script,text=True)
job=json.loads(result)
(root/'research/companion/supervisor-pll-qip-recovery/map-worker.json').write_text(json.dumps(job,indent=2)+'\n')
print(json.dumps(job,indent=2))

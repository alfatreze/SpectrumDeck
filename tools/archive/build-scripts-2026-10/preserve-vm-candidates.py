import subprocess,json,hashlib,tarfile,pathlib,datetime
host=pathlib.Path.cwd(); dest=host/'build/vm-preserved'
common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-o','ConnectTimeout=10','-p','2222','taualpha@127.0.0.1']
def remote(code):
 return subprocess.check_output(['ssh',*common,'python3 -'],input=code,text=True)
roots=['/tmp/spectrumdeck-mmio-response-20261011.owmmw6g6','/tmp/spectrumdeck-bridge-repair-20261010.aBAr0R']
records=[]
for root in roots:
 name=pathlib.Path(root).name
 inventory=f'''import pathlib,hashlib,json,os,stat,subprocess
root=pathlib.Path({root!r})
for n in ('quartus_map','quartus_fit','quartus_sta'):
 assert subprocess.run(['pgrep','-x',n],stdout=subprocess.DEVNULL).returncode!=0
items={{}}
for p in sorted(root.rglob('*')):
 s=p.lstat(); key=str(p.relative_to(root)); mode=stat.S_IMODE(s.st_mode)
 if p.is_symlink(): item={{'type':'symlink','target':os.readlink(p),'mode':mode}}
 elif p.is_file(): item={{'type':'file','size':s.st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'mode':mode}}
 elif p.is_dir(): item={{'type':'directory','mode':mode}}
 else: raise AssertionError('Unsupported file '+str(p))
 items[key]=item
print(json.dumps(items,sort_keys=True))
'''
 before=json.loads(remote(inventory)); archive=dest/(name+'.tar.gz')
 assert not archive.exists(), 'Preserve existing archive'
 with archive.open('wb') as stream:
  subprocess.run(['ssh',*common,'tar','-C',root,'-czf','-','.'],stdout=stream,check=True)
 seen={}
 with tarfile.open(archive) as tf:
  for m in tf:
   key=str(pathlib.PurePosixPath(m.name));
   if key=='.': continue
   assert not key.startswith('/') and '..' not in pathlib.PurePosixPath(key).parts
   if m.isfile():
    data=tf.extractfile(m).read(); item={'type':'file','size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'mode':m.mode}
   elif m.isdir(): item={'type':'directory','mode':m.mode}
   elif m.issym(): item={'type':'symlink','target':m.linkname,'mode':m.mode}
   else: raise AssertionError('Unsupported tar member '+m.name)
   assert key not in seen; seen[key]=item
 assert seen==before, 'Archive differs from source inventory'
 assert json.loads(remote(inventory))==before, 'Source changed during archival'
 record={'remoteRoot':root,'archive':str(archive),'archiveSHA256':hashlib.sha256(archive.read_bytes()).hexdigest(),'inventory':before,'verifiedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Complete recoverable candidate including inputs, failures, reports and databases','remoteRemoved':False}
 (dest/(name+'.json')).write_text(json.dumps(record,indent=2)+'\n')
 records.append(record)
 print(json.dumps({k:v for k,v in record.items() if k!='inventory'}),flush=True)
(dest/'verified-preservation.json').write_text(json.dumps([{k:v for k,v in r.items() if k!='inventory'} for r in records],indent=2)+'\n')

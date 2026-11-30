import subprocess,pathlib,json,hashlib,datetime
base=pathlib.Path.cwd(); folder=base/'build/vm-preserved'; records=json.loads((folder/'verified-preservation.json').read_text()); reviewed=[]
for summary in records:
 archive=pathlib.Path(summary['archive']); assert hashlib.sha256(archive.read_bytes()).hexdigest()==summary['archiveSHA256']
 recordpath=folder/(pathlib.Path(summary['remoteRoot']).name+'.json'); record=json.loads(recordpath.read_text()); assert not record['remoteRemoved']
 script='''import pathlib,hashlib,json,stat,os,subprocess,shutil
root=pathlib.Path(ROOT)
expected=EXPECTED
assert root.parent==pathlib.Path('/tmp') and root.name in ALLOWED
for n in ('quartus_map','quartus_fit','quartus_sta'):
 assert subprocess.run(['pgrep','-x',n],stdout=subprocess.DEVNULL).returncode!=0
for p in pathlib.Path('/proc').iterdir():
 if p.name.isdigit():
  try: cwd=(p/'cwd').resolve(strict=True)
  except (FileNotFoundError,PermissionError): continue
  assert cwd!=root and root not in cwd.parents, 'Process still using candidate '+p.name
items={}
for p in sorted(root.rglob('*')):
 s=p.lstat(); key=str(p.relative_to(root)); mode=stat.S_IMODE(s.st_mode)
 if p.is_symlink(): item={'type':'symlink','target':os.readlink(p),'mode':mode}
 elif p.is_file(): item={'type':'file','size':s.st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'mode':mode}
 elif p.is_dir(): item={'type':'directory','mode':mode}
 else: raise AssertionError('Unsupported file')
 items[key]=item
assert items==expected, 'Candidate changed since verified preservation'
shutil.rmtree(root)
print(json.dumps({'removed':str(root),'freeMiB':shutil.disk_usage('/tmp').free//1024**2}))
'''.replace('ROOT',repr(record['remoteRoot'])).replace('EXPECTED',repr(record['inventory'])).replace('ALLOWED',repr([pathlib.Path(x['remoteRoot']).name for x in records]))
 result=json.loads(subprocess.check_output(['ssh','-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-p','2222','-o','BatchMode=yes','-o','ConnectTimeout=10','taualpha@127.0.0.1','python3 -'],input=script,text=True))
 record.update(remoteRemoved=True,recoveredAtUTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),recovery=result); recordpath.write_text(json.dumps(record,indent=2)+'\n')
 brief={k:v for k,v in record.items() if k!='inventory'}; brief.update(preservedEntries=len(record['inventory']),preservedFiles=sum(v['type']=='file' for v in record['inventory'].values()),inventorySHA256=hashlib.sha256(json.dumps(record['inventory'],sort_keys=True).encode()).hexdigest(),restore='Create original remoteRoot and extract complete archive there; preserve permissions and symlinks.')
 reviewed.append(brief); print(json.dumps(result),flush=True)
(base/'research/companion/supervisor-pll/vm-preservation-review.json').write_text(json.dumps({'state':'verified-complete-preservation-and-space-recovery','candidates':reviewed,'currentFittedDatabasePreserved':'/tmp/spectrumdeck-memory32k-20261011.sfj5h898','archiveContents':'Every regular file, directory and symlink; sizes, SHA256, modes and link targets verified against two inventories before recovery. Full metadata inventories and archives retained locally under ignored build/vm-preserved.'},indent=2)+'\n')

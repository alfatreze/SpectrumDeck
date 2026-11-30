import pathlib,subprocess,json,hashlib,tarfile,re
base=pathlib.Path.cwd();root='/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf'; evidence=base/'research/companion/supervisor-pll-qip-recovery';out=evidence/'completed-supervisor-endpoints';out.mkdir(exist_ok=True)
common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-p','2222','taualpha@127.0.0.1']
script=f'''import pathlib,hashlib,json
r=pathlib.Path({root!r});p=r/'build/supervisor-map-endpoint-review/status.json';s=json.loads(p.read_text());assert s['state']=='completed';assert {{n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in s['inputSHA256']}}==s['inputSHA256'];s['reportSHA256']['build/supervisor-map-endpoint-review/status.json']=hashlib.sha256(p.read_bytes()).hexdigest();print(json.dumps(s))
'''
s=json.loads(subprocess.check_output(['ssh',*common,'python3 -'],input=script,text=True))
code=f'''import pathlib,tarfile,sys
r=pathlib.Path({root!r})
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as tf:
 for n in {list(s['reportSHA256'])!r}:tf.add(r/n,arcname=n,recursive=False)
'''
a=base/'build/supervisor-endpoint-reports.tar.gz'
with a.open('wb') as stream:subprocess.run(['ssh',*common,'python3 -'],input=code.encode(),stdout=stream,check=True)
slack={}
with tarfile.open(a) as tf:
 for m in tf:
  assert m.isfile() and m.name in s['reportSHA256'] and '..' not in pathlib.PurePosixPath(m.name).parts
  data=tf.extractfile(m).read();assert hashlib.sha256(data).hexdigest()==s['reportSHA256'][m.name];p=out/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  if p.suffix=='.rpt':
   match=re.search(r'Worst case slack is ([+-]?\d+\.\d+)',data.decode())
   if match:slack[m.name]=float(match[1])
review={'root':root,'state':'completed-reports-verified','startedAtUTC':s['startedAtUTC'],'completedAtUTC':s['completedAtUTC'],'unchangedInputs':s['unchangedInputs'],'verifiedReportCount':len(s['reportSHA256']),'reportSHA256':s['reportSHA256'],'strictInputs':{'source':'build/enabled-data-map-review/strict-apf.sdc'},'slackNs':slack,'qualification':'All-corner unplaced baseline/strict endpoint diagnostics and raw register clock-edge inventory; no fitted signoff'}
(evidence/'supervisor-endpoint-review.json').write_text(json.dumps(review,indent=2)+'\n');print(json.dumps({k:review[k] for k in ['unchangedInputs','verifiedReportCount','slackNs']},indent=2))

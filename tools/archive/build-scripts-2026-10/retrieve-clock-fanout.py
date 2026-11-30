import pathlib,subprocess,json,hashlib,tarfile,re
base=pathlib.Path.cwd();root='/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf';out=base/'build/supervisor-clock-fanout-retrieved';out.mkdir(exist_ok=True);common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-p','2222','-o','BatchMode=yes','taualpha@127.0.0.1']
script=f'''import pathlib,json,hashlib
r=pathlib.Path({root!r});p=r/'build/supervisor-clock-fanout-review-recovery/status.json';s=json.loads(p.read_text());assert s['state']=='completed';expected=json.loads((r/'build/supervisor-map-endpoint-review/status.json').read_text())['inputSHA256'];assert {{n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in expected}}==expected;s['reportSHA256']['build/supervisor-clock-fanout-review-recovery/status.json']=hashlib.sha256(p.read_bytes()).hexdigest();print(json.dumps(s))
'''
s=json.loads(subprocess.check_output(['ssh',*common,'python3 -'],input=script,text=True));code=f'''import pathlib,tarfile,sys
r=pathlib.Path({root!r})
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as tf:
 for n in {list(s['reportSHA256'])!r}:tf.add(r/n,arcname=n,recursive=False)
'''
a=base/'build/clock-fanout-reports.tar.gz'
with a.open('wb') as stream:subprocess.run(['ssh',*common,'python3 -'],input=code.encode(),stdout=stream,check=True)
with tarfile.open(a) as tf:
 for m in tf:
  assert m.isfile() and m.name in s['reportSHA256'] and '..' not in pathlib.PurePosixPath(m.name).parts
  data=tf.extractfile(m).read();assert hashlib.sha256(data).hexdigest()==s['reportSHA256'][m.name];p=out/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
counts={}
for line in (out/'build/supervisor-clock-fanout-review-recovery/clock-consumers.txt').read_text().splitlines():
 f=[x.strip('{}') for x in re.findall(r'\{[^{}]*\}|\S+',line)]
 if f[0]=='CLOCK':counts[f[1]]={'declaredPositiveRegisters':int(f[5]),'declaredNegativeRegisters':int(f[7])}
 elif f[0]=='FANOUT_COUNT':counts[f[1]]['rawFanoutKeepers']=int(f[2])
r={'state':'completed-hashes-verified-not-domain-qualified','unchangedInputs':s['unchangedInputs'],'reportSHA256':s['reportSHA256'],'counts':counts,'limitation':'Raw fanout crosses PLLs and includes data and clock consumers. clk_74a returns16579keepers vs1822 declared positive registers; do not infer domain ownership. Separate backward clock-pin trace required.'}
(base/'research/companion/supervisor-pll-qip-recovery/clock-fanout-review.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(counts,indent=2))

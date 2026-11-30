import pathlib,hashlib,json,subprocess,tarfile,re
base=pathlib.Path.cwd(); root='/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf'; evidence=base/'research/companion/supervisor-pll-qip-recovery';out=evidence/'completed-map';out.mkdir(exist_ok=True)
common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-o','ConnectTimeout=10','-p','2222','taualpha@127.0.0.1']
script=f'''import pathlib,hashlib,json
r=pathlib.Path({root!r});m=json.loads((r/'build/quartus-input-manifest.json').read_text());files=list((r/'build/timing-audit-post-map').glob('*.rpt'))+[r/n for n in ['src/fpga/ap_core.qsf','src/fpga/output_files/ap_core.map.summary','src/fpga/output_files/ap_core.map.rpt','build/quartus/candidate-flow-status.json','build/quartus/post-map-audit.log','build/quartus/map.log','build/map-worker.log','build/quartus-input-manifest.json']];print(json.dumps({{'root':str(r),'inputSHA256':{{n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in m['sourceSHA256']}},'reportSHA256':{{str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}}}))
'''
v=json.loads(subprocess.check_output(['ssh',*common,'python3 -'],input=script,text=True))
code=f'''import tarfile,sys,pathlib
r=pathlib.Path({root!r})
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as tf:
 for n in {list(v['reportSHA256'])!r}: tf.add(r/n,arcname=n,recursive=False)
'''
archive=base/'build/supervisor-map-reports.tar.gz'
with archive.open('wb') as stream:subprocess.run(['ssh',*common,'python3 -'],input=code.encode(),stdout=stream,check=True)
with tarfile.open(archive) as tf:
 for m in tf:
  assert m.isfile() and m.name in v['reportSHA256'] and '..' not in pathlib.PurePosixPath(m.name).parts
  p=out/m.name;p.parent.mkdir(parents=True,exist_ok=True);data=tf.extractfile(m).read();assert hashlib.sha256(data).hexdigest()==v['reportSHA256'][m.name];p.write_bytes(data)
prep=json.loads((evidence/'preparation.json').read_text());candidate=pathlib.Path(prep['candidate']);old=prep['candidateSourceSHA256'];changed=[n for n in old if old[n]!=v['inputSHA256'][n]]
assert not any(n!='src/fpga/ap_core.qsf' for n in changed)
a=(candidate/'src/fpga/ap_core.qsf').read_text().splitlines();b=(out/'src/fpga/ap_core.qsf').read_text().splitlines();diff=[(x,y) for x,y in zip(a,b) if x!=y];assert len(a)==len(b) and (not diff or len(diff)==1 and all('LAST_QUARTUS_VERSION' in x for x in diff[0]))
summary=(out/'src/fpga/output_files/ap_core.map.summary').read_text();resources={label:int(re.search(re.escape(label)+r'\s*:\s*([\d,]+)',summary)[1].replace(',','')) for label in ['Total registers','Total block memory bits','Total DSP Blocks','Total PLLs']}
clocks={}
for line in (out/'build/timing-audit-post-map/clocks.rpt').read_text().splitlines():
 f=[x.strip() for x in line.split(';')[1:-1]]
 if len(f)==17 and f[1] in ('Generated','Base'):clocks[f[0]]=f
main=[f for n,f in clocks.items() if n.startswith('ic|mp1|') and n.endswith('PLL_OUTPUT_COUNTER|divclk')];assert len(main)==3
for index,f in enumerate(sorted(main,key=lambda f:float(f[2]))):
 period=[1000/112,1000/56,1000/7][index];assert abs(float(f[2])-period)<.02 and abs(float(f[4]))<.001 and f[6]=='50.00' and abs(float(f[5])-period/2)<.02
slack={}
for p in (out/'build/timing-audit-post-map').glob('*.rpt'):
 m=re.search(r'Worst case slack is ([+-]?\d+\.\d+)',p.read_text())
 if m:slack[p.stem]=float(m[1])
coverage={}
for line in (out/'build/timing-audit-post-map/coverage.rpt').read_text().splitlines():
 f=[x.strip() for x in line.split(';')[1:-1]]
 if len(f)==2 and f[1].isdigit():coverage[f[0]]=int(f[1])
report=(out/'src/fpga/output_files/ap_core.map.rpt').read_text();ram=[]
for line in report.splitlines():
 f=[x.strip() for x in line.split(';')[1:-1]]
 if len(f)==9 and ('|sprom:pico_rom|' in f[0] or re.search(r'\|spram:picoram\[[0-3]\].pico_ram\|',f[0])) and f[2] in ('ROM','Simple Dual Port'):ram.append(f)
assert len(ram)==5
for f in ram:
 rom='|sprom:pico_rom|' in f[0];assert (f[3],f[4],f[7])==('8192','32' if rom else '8','262144' if rom else '65536')
 if rom:assert f[1]=='M10K block' and f[8]!='None'
 else:assert (f[5],f[6])==('8192','8')
review={**v,'state':'completed-map-reports-verified','flow':json.loads((out/'build/quartus/candidate-flow-status.json').read_text()),'verifiedReportCount':len(v['reportSHA256']),'verifiedInputCount':len(old),'qsfMetadataChanges':diff,'resources':resources,'supervisorRAMRows':ram,'mainPLLClockRows':main,'coverage':coverage,'postMapWorstSlackNs':slack,'qualification':'Post-map inferred resources and clock waveforms only; consumer pins, strict endpoints, physical packing and all-corner fitted timing remain gates'}
(evidence/'map-review.json').write_text(json.dumps(review,indent=2)+'\n');print(json.dumps({k:review[k] for k in ['verifiedReportCount','verifiedInputCount','resources','coverage','postMapWorstSlackNs']},indent=2))

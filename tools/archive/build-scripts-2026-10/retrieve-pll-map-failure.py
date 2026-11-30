import pathlib,subprocess,json,hashlib
base=pathlib.Path.cwd(); root='/tmp/spectrumdeck-supervisor-pll-map-20261011.qum7mdu_'; out=base/'build/supervisor-pll-map-failure';out.mkdir(exist_ok=True)
common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-o','ConnectTimeout=10']
script=f'''import pathlib,json,hashlib
r=pathlib.Path({root!r});m=json.loads((r/'build/quartus-input-manifest.json').read_text());paths=['build/quartus/map.log','build/quartus/candidate-flow-status.json','build/map-worker.log'];current={{n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in m['sourceSHA256']}};assert current==m['sourceSHA256'];print(json.dumps({{'root':str(r),'verifiedInputCount':len(current),'reports':{{n:hashlib.sha256((r/n).read_bytes()).hexdigest() for n in paths}}}}))
'''
review=json.loads(subprocess.check_output(['ssh',*common,'-p','2222','taualpha@127.0.0.1','python3 -'],input=script,text=True))
for path,digest in review['reports'].items():
 dest=out/path;dest.parent.mkdir(parents=True,exist_ok=True);subprocess.run(['scp',*common,'-P','2222','taualpha@127.0.0.1:'+root+'/'+path,str(dest)],check=True);assert hashlib.sha256(dest.read_bytes()).hexdigest()==digest
review.update(state='failed-preserved',reason='Quartus Error125093: generated QIP self-includes, causing infinite Tcl recursion',elapsedMapSeconds=11.21,localReports=str(out),recovery='Exactly one QIP self-include removed in a separate immutable candidate; no RTL/SDC changes')
(base/'research/companion/supervisor-pll/failed-map-review.json').write_text(json.dumps(review,indent=2)+'\n')
print(json.dumps(review,indent=2))

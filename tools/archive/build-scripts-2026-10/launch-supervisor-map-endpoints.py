import subprocess,json,pathlib,hashlib
base=pathlib.Path.cwd();common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-p','2222','taualpha@127.0.0.1']
folder=subprocess.check_output(['ssh',*common,'python3 -'],input="import tempfile; print(tempfile.mkdtemp(prefix='spectrumdeck-supervisor-endpoint-tools-',dir='/tmp'))",text=True).strip()
files=['review_supervisor_map_endpoints.py','run_fitted_endpoint_audit.py']
for name in files:subprocess.run(['scp','-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-P','2222',str(base/'tools'/name),'taualpha@127.0.0.1:'+folder+'/'+name],check=True)
script=f'''import pathlib,json,subprocess,datetime,hashlib
r=pathlib.Path('/tmp/spectrumdeck-supervisor-qip-recovery-map-20261011.1rvsf4nf'); assert not (r/'build/supervisor-map-endpoint-review').exists()
for n in ('quartus_map','quartus_fit','quartus_sta'): assert subprocess.run(['pgrep','-x',n],stdout=subprocess.DEVNULL).returncode!=0
cmd=['python3',{folder!r}+'/review_supervisor_map_endpoints.py','--candidate-root',str(r),'--quartus-bin','/home/taualpha/intelFPGA_lite/25.1std/quartus/bin']
with (r/'build/supervisor-endpoint-worker.log').open('w') as log:p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
job={{'root':str(r),'pid':p.pid,'startedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'command':cmd,'statusPath':'build/supervisor-map-endpoint-review/status.json','toolSHA256':{{n:hashlib.sha256((pathlib.Path({folder!r})/n).read_bytes()).hexdigest() for n in {files!r}}},'scope':'Baseline/strict four-corner post-map endpoints and every-register clock-edge inventory; no fit or source exceptions'}}
(r/'build/supervisor-endpoint-worker.json').write_text(json.dumps(job,indent=2)+'\\n'); print(json.dumps(job))
'''
job=json.loads(subprocess.check_output(['ssh',*common,'python3 -'],input=script,text=True));(base/'research/companion/supervisor-pll-qip-recovery/supervisor-endpoint-worker.json').write_text(json.dumps(job,indent=2)+'\n');print(json.dumps(job,indent=2))

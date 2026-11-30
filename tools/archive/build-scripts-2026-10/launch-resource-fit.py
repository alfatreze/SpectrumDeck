import subprocess,json,hashlib
from pathlib import Path
root=Path.cwd();common=['-i','/Users/abel.santos/.ssh/taualpha_vm_ed25519','-o','BatchMode=yes','-o','ConnectTimeout=10']
driver=root/'tools/run_resource_fit.py';expected=json.loads((root/'research/companion/memory32k/fit-preflight.json').read_text())['driverSHA256'];assert hashlib.sha256(driver.read_bytes()).hexdigest()==expected
for src,dest in [(driver,'/tmp/spectrumdeck-resource-fit-20261011.py'),(root/'build/memory-fit-inputs.json','/tmp/spectrumdeck-memory-fit-inputs-20261011.json')]:subprocess.run(['scp',*common,'-P','2222',str(src),'taualpha@127.0.0.1:'+dest],check=True)
script='''import pathlib,subprocess,datetime,json,hashlib,shutil
root=pathlib.Path('/tmp/spectrumdeck-memory32k-20261011.sfj5h898');driver=pathlib.Path('/tmp/spectrumdeck-resource-fit-20261011.py')
assert hashlib.sha256(driver.read_bytes()).hexdigest()==EXPECTED
assert shutil.disk_usage('/tmp').free>1024**3, 'Insufficient free VM disk before diagnostic fit'
for name in ('quartus_fit','quartus_map','quartus_sta'):assert subprocess.run(['pgrep','-x',name],stdout=subprocess.DEVNULL).returncode!=0,'Another Quartus job is active'
command=['python3',str(driver),'--candidate-root',str(root),'--quartus-bin','/home/taualpha/intelFPGA_lite/25.1std/quartus/bin','--verified-inputs','/tmp/spectrumdeck-memory-fit-inputs-20261011.json']
with (root/'build/resource-fit-worker.log').open('w') as stream:p=subprocess.Popen(command,cwd=root,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
job={'root':str(root),'pid':p.pid,'startedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'driverSHA256':EXPECTED,'command':command,'statusPath':'build/resource-fit-review/status.json','elapsedEstimateHours':[3,6],'scope':'fit/STA/four-corner baseline and strict audits; no assembly or deployment'}
(root/'build/resource-fit-worker.json').write_text(json.dumps(job,indent=2)+'\\n');print(json.dumps(job))
'''.replace('EXPECTED',repr(expected))
r=json.loads(subprocess.check_output(['ssh',*common,'-p','2222','taualpha@127.0.0.1','python3 -'],input=script,text=True))
(root/'research/companion/memory32k/fit-worker.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))

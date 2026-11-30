#!/usr/bin/env python3
"""Dependency-hashed rebuild of the finite probe; frozen ROM must match exactly."""
import hashlib,json,subprocess,tempfile,shutil,shlex
from pathlib import Path
from build_firmware import write_hex,check_reset_vector
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ev=ROOT/'research/companion/diagnostic-target';proof=json.loads((ev/'native-companion-island-results.json').read_text());old=Path(proof['build'])
 prep=json.loads((ev/'native-fullcore-preparation.json').read_text());candidate=Path(prep['candidate'])
 c=[n for n in proof['sourceSHA256'] if n.endswith('.c')]
 assert c[0]=='tests/firmware_native_companion_probe.c'
 for n in c+['src/firmware/start.S','src/firmware/system.ld']:assert sha(ROOT/n)==proof['sourceSHA256'][n],n
 work=Path(tempfile.mkdtemp(prefix='spectrumdeck-native-firmware-deps-'));shutil.copy2(old/'catalog_fixture.h',work/'catalog_fixture.h')
 before={str(p):sha(p) for p in (ROOT/'src/companion').glob('*.h')}
 llvm=Path('/opt/homebrew/opt/llvm/bin');lld=ROOT/'build/toolchain/lld/23.1.1/bin/ld.lld';objects=[]
 for n in ['src/firmware/start.S',*c]:
  obj=work/(Path(n).stem+'.o');objects.append(str(obj))
  subprocess.run([str(llvm/'clang'),'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-mno-relax','-ffreestanding','-fno-builtin','-ffunction-sections','-fdata-sections','-Os','-g','-fstack-usage','-MMD','-Isrc/companion','-I'+str(work),'-c',n,'-o',str(obj)],cwd=ROOT,check=True)
 subprocess.run([str(lld),'--no-relax','--gc-sections','-T','src/firmware/system.ld',*objects,'-Map='+str(work/'probe.map'),'-o',str(work/'probe.elf')],cwd=ROOT,check=True)
 check_reset_vector(work/'probe.elf',str(llvm/'llvm-nm'))
 subprocess.run([str(llvm/'llvm-objcopy'),'--output-target=binary',str(work/'probe.elf'),str(work/'probe.bin')],check=True)
 write_hex(work/'probe.bin',work/'probe.hex',capacity=16384)
 assert (work/'probe.bin').read_bytes()==(old/'probe.bin').read_bytes(),'Rebuilt executable bytes differ'
 assert sha(work/'probe.hex')==sha(candidate/'src/firmware/firmware.hex'),'Frozen ROM differs'
 assert before=={str(p):sha(p) for p in (ROOT/'src/companion').glob('*.h')},'Headers changed during compilation'
 dependencies={}
 for p in work.glob('*.d'):
  for n in shlex.split(p.read_text().replace('\\\n',' ').split(':',1)[1]):
   source=Path(n);source=source if source.is_absolute() else ROOT/source
   label='catalog_fixture.h' if source==work/'catalog_fixture.h' else str(source.relative_to(ROOT))
   dependencies[label]=sha(source)
 for n in dependencies:
  if n.endswith('.h') and n!='catalog_fixture.h':
   dest=work/'headers'/n;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/n,dest)
 tools={}
 for p in [llvm/'clang',llvm/'llvm-nm',llvm/'llvm-objcopy',lld]:
  v=subprocess.run([str(p),'--version'],capture_output=True,text=True);(work/(p.name+'-version.txt')).write_text(v.stdout+v.stderr)
  tools[p.name]={'path':str(p),'binarySHA256':sha(p),'version':v.stdout.splitlines()[0]}
 saved=ROOT/'build'/work.name;shutil.copytree(work,saved)
 report={'state':'passed-byte-identical-frozen-ROM','build':str(saved),'dependencySHA256':dependencies,'toolBinaries':tools,'romSHA256':sha(work/'probe.hex'),'binaryBytes':(work/'probe.bin').stat().st_size,'frozenPreparationSHA256':sha(ev/'native-fullcore-preparation.json'),'toolSHA256':sha(Path(__file__)),'generatedSHA256':{str(p.relative_to(saved)):sha(p) for p in saved.rglob('*') if p.is_file()},'limits':'Exact compiled protocol exerciser reproduction and include dependencies; not product firmware/native boot/renderer or physical execution qualification.'}
 (ev/'native-fullcore-firmware-rebuild.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS byte-identical frozen ROM:',report['binaryBytes'],'bytes;',len(dependencies),'compiler dependencies')
if __name__=='__main__':main()

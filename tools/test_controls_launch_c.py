#!/usr/bin/env python3
"""Sanitizer differential checks and freestanding RV32I compile, no deployment."""
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile
from compact_controls import encode_profile,decode_profile,seal
from launch_recipes import tape48_template,encode_recipe,decode_recipe,operation
ROOT=Path(__file__).resolve().parents[1]

def main():
    clang='/opt/homebrew/opt/llvm/bin/clang';out=ROOT/'research/companion/controls-launch';out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-controls-') as directory:
        temp=Path(directory);exe=temp/'probe'
        subprocess.run([clang,'-std=c99','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-I'+str(ROOT/'src/companion'),str(ROOT/'src/companion/controls_launch.c'),str(ROOT/'tests/controls_launch_probe.c'),'-o',str(exe)],check=True)
        profile=json.loads((ROOT/'fixtures/controls/qaop.json').read_text())
        blobs=[encode_profile(profile),encode_recipe(tape48_template('a'*64,'b'*64))]
        maximum=json.loads(json.dumps(profile));maximum['actions']=[];maximum['bindings']=[]
        for i in range(32):maximum['actions'].append({'id':f'a{i}','name':'ç'*16,'behavior':'sequence','targets':{'keys':[0,36],'joystick':[]},'frames':120,'steps':[{'targets':{'keys':[j%40],'joystick':[]},'frames':37} for j in range(16)]})
        blobs.append(encode_profile(maximum));profile['name']=profile['id'];blobs.append(encode_profile(profile))
        checked=valid=0;rng=random.Random(71)
        def probe(blob):
            nonlocal checked,valid
            decoder=decode_profile if blob[:4]==b'SDCP' else decode_recipe
            try:decoder(blob);expected=True
            except ValueError:expected=False
            path=temp/'case.bin';path.write_bytes(blob)
            result=subprocess.run([str(exe),str(path)],capture_output=True,text=True)
            if result.returncode not in (0,1):raise AssertionError(result.stderr)
            assert (result.returncode==0)==expected, (result.stdout,result.stderr,blob.hex())
            checked+=1;valid+=expected
        for blob in blobs:
            probe(blob)
            for n in range(min(100,len(blob))):probe(blob[:n])
            for offset in range(64):
                bad=bytearray(blob);bad[offset]^=0x80;probe(bad)
            for _ in range(120):
                bad=bytearray(blob)
                for _ in range(3):bad[rng.randrange(len(bad))]=rng.randrange(256)
                probe(seal(bad))
        subprocess.run([clang,'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-fno-builtin','-fstack-usage','-Wall','-Wextra','-Werror','-c',str(ROOT/'src/companion/controls_launch.c'),'-o',str(temp/'controls_launch.o')],check=True)
        report={'differentialCases':checked,'acceptedCases':valid,'rejectedCases':checked-valid,'sanitizers':'address,undefined','riscv32':'freestanding RV32I object compiled; not linked into production firmware','stackUsage':(temp/'controls_launch.su').read_text(),'sourceSHA256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'src/companion/controls_launch.c',ROOT/'src/companion/controls_launch.h']},'limits':['Caller retains immutable input buffer up to 16 KiB','Read-only binary views, no hardware input/launch executor','No timing/APF/SD/Pocket qualification']}
        (out/'c-test-results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))

if __name__=='__main__':main()

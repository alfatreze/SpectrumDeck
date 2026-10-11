#!/usr/bin/env python3
"""Deferred mount reads compared against the synchronous catalog oracle."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from test_catalog_reader import synthetic, extended_stride

ROOT=Path(__file__).resolve().parents[1]

def main():
    source=['src/companion/catalog_reader.c','src/companion/catalog_reader.h',
            'tests/catalog_async_mount_probe.c','tools/test_catalog_async_mount.py']
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-async-mount-') as directory:
        temp=Path(directory);exe=temp/'probe'
        subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g',
                        '-fsanitize=address,undefined','-Isrc/companion',source[0],source[2],
                        '-o',str(exe)],cwd=ROOT,check=True)
        fixture=(ROOT/'fixtures/library-v1/index.bin').read_bytes()
        results=[]
        for name,data in [('empty',synthetic(0)),('fixture',fixture),('extended-stride',extended_stride(fixture))]:
            path=temp/'index.bin';path.write_bytes(data)
            output=subprocess.check_output([str(exe),str(path)],text=True).strip()
            results.append({'case':name,'bytes':len(data),'inputSHA256':hashlib.sha256(data).hexdigest(),'result':output})
        result={'qualification':'Host sanitized deferred mount only; no APF transport/page/string/timeout/device qualification',
                'cases':results,'sourceSHA256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in source}}
        output=ROOT/'research/companion/catalog-reader/async-mount-results.json'
        output.write_text(json.dumps(result,indent=2)+'\n')
        print('\n'.join(r['case']+': '+r['result'] for r in results))

if __name__=='__main__':main()

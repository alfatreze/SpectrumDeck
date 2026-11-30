#!/usr/bin/env python3
"""Compare freestanding C paging against the independent Python decoder."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import uuid
import catalog as c

ROOT=Path(__file__).resolve().parents[1]

def recalc(data):
    data=bytearray(data)
    struct.pack_into('<I',data,52,c.CRC(data[64:]))
    struct.pack_into('<I',data,56,0)
    struct.pack_into('<I',data,56,c.CRC(data[:64]))
    return data

def synthetic(count):
    games=[];releases=[];strings=bytearray();interned={}
    def intern(text):
        if text not in interned:
            interned[text]=len(strings);strings.extend(text.encode()+b'\0')
        return interned[text]
    for i in range(count):
        releases.append(c.RELEASE.pack(hashlib.sha256(str(i).encode()).digest(),intern(f'Games/{i}.tap'),i+1,1,1,0,0,0,0,0,0,intern('Test'),bytes(8)))
        games.append(c.GAME.pack(uuid.UUID(int=i+1).bytes,intern(f'Café {i:05}'),intern(str(i)),intern('Details'),i,1,0,0,0,0,0,1,7,bytes(8)))
    payload=b''.join(games+releases)+strings
    fields=[b'SDEKIDX1',1,0,64,64+len(payload),42,count,count,64,64+count*64,64+count*144,len(strings),64,80,c.CRC(payload),0,0]
    fields[-2]=c.CRC(c.HEADER.pack(*fields))
    return c.HEADER.pack(*fields)+payload

def extended_stride(data):
    fields=list(c.HEADER.unpack_from(data));ng,nr,go,ro,so=fields[6:11]
    payload=b''.join(data[go+i*64:go+(i+1)*64]+bytes(4) for i in range(ng))
    payload+=b''.join(data[ro+i*80:ro+(i+1)*80]+bytes(4) for i in range(nr))
    payload+=data[so:]
    fields[2]=1;fields[4]=64+len(payload);fields[9]=64+ng*68
    fields[10]=fields[9]+nr*84;fields[12:14]=[68,84];fields[14]=c.CRC(payload);fields[15]=0
    fields[15]=c.CRC(c.HEADER.pack(*fields))
    return c.HEADER.pack(*fields)+payload

def main():
    with tempfile.TemporaryDirectory(prefix='spectrumdeck-catalog-') as directory:
        temp=Path(directory);exe=temp/'probe'
        subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined','-Isrc/companion','src/companion/catalog_reader.c','tests/catalog_reader_probe.c','-o',str(exe)],cwd=ROOT,check=True)
        def probe(data):
            path=temp/'index.bin';path.write_bytes(data)
            return subprocess.check_output([str(exe),str(path)],text=True)
        results=[]
        fixture=(ROOT/'fixtures/library-v1/index.bin').read_bytes()
        for name,data in [('fixture',fixture),('empty',synthetic(0)),('extended-stride',extended_stride(fixture)),('large',synthetic(10000))]:
            decoded=c.decode_catalog(data);output=probe(data)
            assert 'REJECT' not in output
            for i,g in enumerate(decoded['games']):assert f"GAME {i} {g['title']}\n" in output
            for i,r in enumerate(decoded['releases']):assert f"RELEASE {i} {r['bytes']} {r['formatId']} {r['modelId']} {r['path']}\n" in output
            results.append({'case':name,'games':len(decoded['games']),'bytes':len(data),'measurement':output.splitlines()[-1]})
        malformed=[fixture[:63],fixture[:-1],fixture+b'x',fixture[:100]+b'x'+fixture[101:]]
        for offset,fmt,value in [(36,'<I',64),(48,'<H',63),(60,'<I',1),(64+44,'<H',2),(64+28,'<I',1),(64+16,'<I',1),(64+20*64+44,'<I',1)]:
            data=bytearray(fixture);struct.pack_into(fmt,data,offset,value);malformed.append(recalc(data))
        fields=c.HEADER.unpack_from(fixture);so=fields[10]
        for invalid in [b'\xc0\xaf',b'\xed\xa0\x80',b'\xf4\x90\x80\x80',b'\xe2\x82\0']:
            data=bytearray(fixture);title=struct.unpack_from('<I',data,80)[0];data[so+title:so+title+len(invalid)]=invalid;malformed.append(recalc(data))
        data=bytearray(fixture);path=struct.unpack_from('<I',data,fields[9]+32)[0];data[so+path:so+path+3]=b'../';malformed.append(recalc(data))
        for data in malformed:
            try:c.decode_catalog(data)
            except (ValueError,UnicodeError):pass
            else:raise AssertionError('oracle accepted malformed case')
            assert 'REJECT' in probe(data)
        # Every possible individual header-byte corruption must fail closed.
        for offset in range(64):
            data=bytearray(fixture);data[offset]^=0x80;assert 'REJECT' in probe(data)
        llvm='/opt/homebrew/opt/llvm/bin/clang'
        subprocess.run([llvm,'--target=riscv32-unknown-elf','-march=rv32i','-mabi=ilp32','-Os','-ffreestanding','-fno-builtin','-fstack-usage','-Wall','-Wextra','-Werror','-c',str(ROOT/'src/companion/catalog_reader.c'),'-o',str(temp/'catalog_reader.o')],check=True)
        report={'validCases':results,'malformedCases':len(malformed)+64,'sanitizers':'address,undefined','riscv32':'freestanding RV32I object compiled; not linked into production firmware','stackUsage':(temp/'catalog_reader.su').read_text()}
        out=ROOT/'research/companion/catalog-reader';out.mkdir(parents=True,exist_ok=True);(out/'test-results.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))

if __name__=='__main__':main()

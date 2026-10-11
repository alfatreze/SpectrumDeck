"""Host A/B override storage and edit session. APF persistence is not wired."""
import copy
import json
import os
from pathlib import Path
import re
import struct
import zlib
from input_profiles import validate_profile

HEADER=struct.Struct('<8sHH5I')
CAPACITY=1024*1024
CRC=lambda b:zlib.crc32(b)&0xffffffff

class GenerationConflict(ValueError):pass

def validate_overrides(value):
    if not isinstance(value,dict) or len(value)>64:raise ValueError('override limit')
    output={}
    for release,profile in value.items():
        if not isinstance(release,str) or not re.fullmatch('[0-9a-f]{64}',release):raise ValueError('release hash')
        profile=validate_profile(profile)
        if profile['releaseSHA256'] not in (None,release):raise ValueError('override release mismatch')
        profile['releaseSHA256']=release;output[release]=profile
    return output

def encode(generation,overrides):
    if type(generation) is not int or not 1<=generation<=0xffffffff:raise ValueError('generation')
    payload=json.dumps({'version':1,'overrides':validate_overrides(overrides)},sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    if len(payload)>CAPACITY:raise ValueError('override payload too large')
    fields=[b'SDEKSAV1',1,0,generation,len(payload),CRC(payload),0,0]
    fields[-2]=CRC(HEADER.pack(*fields));return HEADER.pack(*fields),payload

def decode(data):
    if len(data)!=HEADER.size+CAPACITY:raise ValueError('storage allocation')
    fields=HEADER.unpack_from(data)
    magic,major,minor,generation,length,pc,hc,flags=fields
    if (magic,major,minor,flags)!=(b'SDEKSAV1',1,0,0) or not generation or length>CAPACITY:raise ValueError('storage header')
    fields=list(fields);fields[-2]=0
    if CRC(HEADER.pack(*fields))!=hc or CRC(data[HEADER.size:HEADER.size+length])!=pc:raise ValueError('storage CRC')
    payload=json.loads(data[HEADER.size:HEADER.size+length])
    if not isinstance(payload,dict) or set(payload)!= {'version','overrides'} or type(payload['version']) is not int or payload['version']!=1:raise ValueError('storage version')
    return generation,validate_overrides(payload['overrides'])

class ProfileStore:
    def __init__(self,directory):self.directory=Path(directory)

    def candidates(self):
        found=[]
        for name in ('overrides-a.bin','overrides-b.bin'):
            try:
                path=self.directory/name
                if path.is_symlink() or path.stat().st_size!=HEADER.size+CAPACITY:continue
                generation,value=decode(path.read_bytes());found.append((generation,name,value))
            except (OSError,ValueError,TypeError,KeyError,UnicodeError):continue
        return sorted(found,key=lambda record:record[0],reverse=True)

    def load(self):
        records=self.candidates()
        if not records:return 0,{}
        if len(records)>1 and records[0][0]==records[1][0] and records[0][2]!=records[1][2]:raise GenerationConflict('conflicting equal generations')
        return records[0][0],copy.deepcopy(records[0][2])

    def save(self,overrides,expected_generation,fault=None):
        if self.directory.is_symlink():raise ValueError('symlink save directory')
        self.directory.mkdir(parents=True,exist_ok=True)
        lock=self.directory/'.override.lock';descriptor=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        try:
            os.write(descriptor,str(os.getpid()).encode());os.fsync(descriptor)
            current,_=self.load()
            if type(expected_generation) is not int or expected_generation!=current:raise GenerationConflict(f'expected generation {expected_generation}, found {current}')
            header,payload=encode(current+1,overrides)
            candidates=self.candidates();active=candidates[0][1] if candidates else None
            name='overrides-b.bin' if active=='overrides-a.bin' else 'overrides-a.bin'
            path=self.directory/name
            if path.is_symlink():raise ValueError('symlink save slot')
            flags=os.O_RDWR|os.O_CREAT
            if hasattr(os,'O_NOFOLLOW'):flags|=os.O_NOFOLLOW
            with os.fdopen(os.open(path,flags,0o600),'r+b') as stream:
                stream.truncate(HEADER.size+CAPACITY)
                stream.seek(0);stream.write(bytes(HEADER.size));stream.flush();os.fsync(stream.fileno())
                if fault:fault('invalidated')
                stream.seek(HEADER.size);stream.write(payload);stream.flush();os.fsync(stream.fileno())
                if fault:fault('payload-written')
                stream.seek(0);stream.write(header);stream.flush();os.fsync(stream.fileno())
                if fault:fault('header-written')
            directory_fd=os.open(self.directory,os.O_RDONLY)
            try:os.fsync(directory_fd)
            finally:os.close(directory_fd)
            generation,loaded=decode(path.read_bytes())
            if generation!=current+1 or loaded!=validate_overrides(overrides):raise ValueError('save readback mismatch')
            if fault:fault('verified')
            return generation
        finally:os.close(descriptor);lock.unlink()

class EditSession:
    def __init__(self,store,release,profile=None):
        if not re.fullmatch('[0-9a-f]{64}',release):raise ValueError('release hash')
        self.store=store;self.release=release;self.generation,self.overrides=store.load()
        if profile is None:
            if release not in self.overrides:raise ValueError('no saved profile for release')
            profile=self.overrides[release]
        self.current=validate_profile(profile)
        if self.current['releaseSHA256'] not in (None,release):raise ValueError('profile release mismatch')
        self.current['releaseSHA256']=release;self.initial=copy.deepcopy(self.current)
        self.history=[];self.status='Unchanged';self.error=None

    def apply(self,profile):
        candidate=validate_profile(profile)
        if candidate['releaseSHA256'] not in (None,self.release):raise ValueError('profile release mismatch')
        candidate['releaseSHA256']=self.release
        self.history.append(copy.deepcopy(self.current));self.history=self.history[-16:]
        self.current=candidate;self.status='Unsaved';self.error=None

    def undo(self):
        if self.history:self.current=self.history.pop();self.status='Unsaved';self.error=None

    def cancel(self):
        self.current=copy.deepcopy(self.initial);self.history=[];self.status='Unchanged';self.error=None

    def save(self,fault=None):
        pending=copy.deepcopy(self.overrides);pending[self.release]=self.current
        try:self.generation=self.store.save(pending,self.generation,fault)
        except (OSError,ValueError,RuntimeError) as error:
            self.status='Session only';self.error=str(error);return False
        self.overrides=validate_overrides(pending);self.initial=copy.deepcopy(self.current);self.history=[];self.status='Saved';self.error=None;return True

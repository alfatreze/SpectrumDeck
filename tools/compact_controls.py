"""Canonical bounded v1 control-preset container; no hardware or storage writes."""
import struct
import zlib
from input_profiles import BUTTONS, JOYSTICK, validate_profile

HEADER=struct.Struct('<4sHHII32sHHHHBBBBHH')
ACTION=struct.Struct('<HHBBHHHQI')
BINDING=struct.Struct('<HBBI')
STEP=struct.Struct('<QBBHI')
MAX_BYTES=16384
BEHAVIORS=('hold','pulse','toggle','sequence')
MODES=('none','kempston','sinclair','cursor')

def need(ok,message):
    if not ok:raise ValueError(message)

def mask(items,choices):return sum(1<<choices.index(item) for item in items)
def members(bits,choices):return [item for i,item in enumerate(choices) if bits & (1<<i)]
def checksum(blob):return zlib.crc32(blob[:12]+bytes(4)+blob[16:])&0xffffffff

def seal(blob):
    result=bytearray(blob);struct.pack_into('<I',result,12,checksum(result));return bytes(result)

def check(blob,magic,header_size,limit):
    need(isinstance(blob,(bytes,bytearray)) and header_size<=len(blob)<=limit,'container size')
    need(blob[:4]==magic and struct.unpack_from('<HH',blob,4)==(1,header_size),'container version')
    need(struct.unpack_from('<I',blob,8)[0]==len(blob),'container length')
    need(struct.unpack_from('<I',blob,12)[0]==checksum(blob),'container CRC')

class Strings:
    def __init__(self):self.data=bytearray();self.offsets={}
    def add(self,text):
        if text not in self.offsets:
            raw=text.encode('utf-8');need(0<len(raw)<=255 and b'\0' not in raw,'text')
            self.offsets[text]=len(self.data);self.data.extend(bytes([len(raw)])+raw)
        return self.offsets[text]

def string(pool,offset):
    need(offset<len(pool),'text offset');n=pool[offset];need(n and offset+1+n<=len(pool),'text length')
    try:result=pool[offset+1:offset+1+n].decode('utf-8')
    except UnicodeError as error:raise ValueError('text UTF-8') from error
    need('\0' not in result,'text NUL');return result

def target(bits,joy):
    need(bits<1<<40 and bits.bit_count()<=8 and joy<32 and (bits or joy),'target mask')
    return {'keys':[i for i in range(40) if bits>>i&1],'joystick':members(joy,JOYSTICK)}

def encode_profile(value):
    p=validate_profile(value);strings=Strings()
    for text in (p['id'],p['name']):
        raw=text.encode('utf-8');strings.offsets.setdefault(text,len(strings.data));strings.data.extend(bytes([len(raw)])+raw)
    actions=bytearray();bindings=bytearray();steps=bytearray();step_count=0
    for a in p['actions']:
        actions.extend(ACTION.pack(strings.add(a['id']),strings.add(a['name']),BEHAVIORS.index(a['behavior']),
            mask(a['targets']['joystick'],JOYSTICK),a['frames'],step_count,len(a['steps']),
            sum(1<<k for k in a['targets']['keys']),0))
        for step in a['steps']:
            steps.extend(STEP.pack(sum(1<<k for k in step['targets']['keys']),mask(step['targets']['joystick'],JOYSTICK),0,step['frames'],0))
        step_count+=len(a['steps'])
    identities=[a['id'] for a in p['actions']]
    for b in p['bindings']:bindings.extend(BINDING.pack(mask(b['buttons'],BUTTONS),b['layer'],identities.index(b['action']),0))
    payload=actions+bindings+steps+strings.data;total=64+len(payload);need(total<=MAX_BYTES,'profile capacity')
    header=HEADER.pack(b'SDCP',1,64,total,0,bytes.fromhex(p['releaseSHA256']) if p['releaseSHA256'] else bytes(32),
        int(p['releaseSHA256'] is None),len(p['actions']),len(p['bindings']),step_count,
        MODES.index(p['joystickMode']),p['layers'],p['escape']['holdFrames'],0,
        mask(p['escape']['buttons'],BUTTONS),len(strings.data))
    return seal(header+payload)

def decode_profile(blob):
    check(blob,b'SDCP',64,MAX_BYTES)
    _,_,_,_,_,digest,flags,na,nb,ns,mode,layers,hold,reserved,escape,nt=HEADER.unpack_from(blob)
    need(flags in (0,1) and not reserved and 1<=na<=32 and nb<=32 and ns<=512 and mode<len(MODES),'profile header')
    need(not flags or digest==bytes(32),'generic digest')
    base=64+na*ACTION.size+nb*BINDING.size+ns*STEP.size;need(base+nt==len(blob),'profile sections');pool=blob[base:]
    identity=string(pool,0);name=string(pool,1+pool[0]);actions=[];cursor=0
    for i in range(na):
        aid,label,behavior,joy,frames,first,count,bits,r=ACTION.unpack_from(blob,64+i*ACTION.size)
        need(behavior<len(BEHAVIORS) and not r and first==cursor and count<=16 and first+count<=ns,'action record')
        sequence=[]
        for j in range(first,first+count):
            k,y,r0,f,r1=STEP.unpack_from(blob,64+na*ACTION.size+nb*BINDING.size+j*STEP.size)
            need(not r0 and not r1,'step reserved');sequence.append({'targets':target(k,y),'frames':f})
        actions.append({'id':string(pool,aid),'name':string(pool,label),'behavior':BEHAVIORS[behavior],
            'targets':target(bits,joy),'frames':frames,'steps':sequence});cursor+=count
    need(cursor==ns and escape<1<<len(BUTTONS),'step/escape bounds');bindings=[]
    for i in range(nb):
        buttons,layer,action,r=BINDING.unpack_from(blob,64+na*ACTION.size+i*BINDING.size)
        need(buttons<1<<len(BUTTONS) and action<na and not r,'binding record')
        bindings.append({'buttons':members(buttons,BUTTONS),'layer':layer,'action':actions[action]['id']})
    p={'version':1,'id':identity,'name':name,'releaseSHA256':None if flags else digest.hex(),
        'joystickMode':MODES[mode],'actions':actions,'bindings':bindings,'layers':layers,
        'escape':{'buttons':members(escape,BUTTONS),'holdFrames':hold}}
    p=validate_profile(p);need(encode_profile(p)==bytes(blob),'noncanonical profile');return p

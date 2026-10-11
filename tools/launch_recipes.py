"""Bounded keyboardless-launch compiler and acknowledged host executor.

No real machine writes. Qualification and condition signals belong to a future
adapter; example recipes are deliberately not hardware-qualified.
"""
import copy
import re
import struct
from compact_controls import need,check,seal
from spectrum_keyboard import key_ids

HEADER=struct.Struct('<4sHHII32s32sBBHIII')
RECORD=struct.Struct('<BBHIQ')
MODELS=('48k','128k','pentagon')
FORMATS=('tap','tzx','z80','sna','dsk','trd','vhd')
OPS=('CONFIGURE','MOUNT_MEDIA','RESTORE_SNAPSHOT','RELEASE_GUEST','PRESS_KEYS','RELEASE_KEYS',
     'WAIT_FRAMES','WAIT_CONDITION','TAPE_PLAY','TAPE_STOP','SELECT_VOLUME','FINISH','FAIL')
CONDITIONS=('BOOT_READY','MEDIA_READY','LOAD_COMPLETE')
COMMANDS=frozenset(('CONFIGURE','MOUNT_MEDIA','RESTORE_SNAPSHOT','RELEASE_GUEST','TAPE_PLAY','TAPE_STOP','SELECT_VOLUME'))
MAX_BYTES=4096

def integer(value,lo,hi):return type(value) is int and lo<=value<=hi

def validate_recipe(value):
    need(isinstance(value,dict) and set(value)=={'version','releaseSHA256','romSHA256','model','format','timeoutFrames','operations'},'recipe fields')
    need(type(value['version']) is int and value['version']==1,'recipe version')
    for field in ('releaseSHA256','romSHA256'):need(isinstance(value[field],str) and re.fullmatch('[0-9a-f]{64}',value[field]),'recipe identity')
    need(value['model'] in MODELS and value['format'] in FORMATS,'recipe model/format')
    need(integer(value['timeoutFrames'],1,36000),'recipe timeout')
    ops=value['operations'];need(isinstance(ops,list) and 1<=len(ops)<=64,'operation count')
    for i,op in enumerate(ops):
        need(isinstance(op,dict) and set(op)=={'op','arg','keys','timeoutFrames'},'operation fields')
        name=op['op'];need(name in OPS and integer(op['arg'],0,65535) and integer(op['timeoutFrames'],0,36000),'operation values')
        keys=op['keys'];need(isinstance(keys,list) and len(keys)<=8 and all(integer(k,0,39) for k in keys) and len(set(keys))==len(keys),'operation keys')
        need(bool(keys)==(name in ('PRESS_KEYS','RELEASE_KEYS')),'key operation')
        if name in COMMANDS or name=='WAIT_CONDITION':need(1<=op['timeoutFrames']<=value['timeoutFrames'],'operation timeout')
        else:need(op['timeoutFrames']==0,'unused timeout')
        if name=='WAIT_FRAMES':need(1<=op['arg']<=value['timeoutFrames'],'wait frames')
        elif name=='WAIT_CONDITION':need(op['arg']<len(CONDITIONS),'condition')
        elif name=='SELECT_VOLUME':need(op['arg']<=15,'volume')
        elif name=='FAIL':need(1<=op['arg']<=255,'failure code')
        else:need(op['arg']==0,'unused argument')
        if name in ('FINISH','FAIL'):need(i==len(ops)-1,'terminal operation')
    need(ops[-1]['op'] in ('FINISH','FAIL'),'missing terminal')
    if value['format'] not in ('z80','sna'):need(all(op['op']!='RESTORE_SNAPSHOT' for op in ops),'snapshot format')
    return copy.deepcopy(value)

def encode_recipe(value):
    r=validate_recipe(value);payload=b''.join(RECORD.pack(OPS.index(o['op']),0,o['arg'],o['timeoutFrames'],sum(1<<k for k in o['keys'])) for o in r['operations'])
    header=HEADER.pack(b'SDLR',1,96,96+len(payload),0,bytes.fromhex(r['releaseSHA256']),bytes.fromhex(r['romSHA256']),
        MODELS.index(r['model']),FORMATS.index(r['format']),len(r['operations']),r['timeoutFrames'],0,0)
    return seal(header+payload)

def decode_recipe(blob):
    check(blob,b'SDLR',96,MAX_BYTES)
    _,_,_,_,_,release,rom,model,format_id,count,timeout,r0,r1=HEADER.unpack_from(blob)
    need(not r0 and not r1 and model<len(MODELS) and format_id<len(FORMATS) and 1<=count<=64 and len(blob)==96+count*16,'recipe header')
    operations=[]
    for i in range(count):
        op,reserved,arg,limit,bits=RECORD.unpack_from(blob,96+i*16)
        need(op<len(OPS) and not reserved and bits<1<<40,'recipe record')
        operations.append({'op':OPS[op],'arg':arg,'keys':[k for k in range(40) if bits>>k&1],'timeoutFrames':limit})
    r=validate_recipe({'version':1,'releaseSHA256':release.hex(),'romSHA256':rom.hex(),'model':MODELS[model],
        'format':FORMATS[format_id],'timeoutFrames':timeout,'operations':operations})
    need(encode_recipe(r)==bytes(blob),'noncanonical recipe');return r

def operation(name,arg=0,keys=(),timeout=0):return {'op':name,'arg':arg,'keys':list(keys),'timeoutFrames':timeout}
def identity(recipe):return tuple(recipe[field] for field in ('releaseSHA256','romSHA256','model','format'))

def tape48_template(release,rom):
    # 48K BASIC token entry: J = LOAD; SYMBOL SHIFT+P = quote; ENTER executes.
    ops=[operation('CONFIGURE',timeout=120),operation('MOUNT_MEDIA',timeout=600),operation('RELEASE_GUEST',timeout=120),
         operation('WAIT_CONDITION',0,timeout=600)]
    for names in [('J',),('SYMBOL_SHIFT','P'),('SYMBOL_SHIFT','P'),('ENTER',)]:
        keys=key_ids(names);ops.extend([operation('PRESS_KEYS',keys=keys),operation('WAIT_FRAMES',3),operation('RELEASE_KEYS',keys=keys),operation('WAIT_FRAMES',3)])
    ops.extend([operation('TAPE_PLAY',timeout=120),operation('WAIT_CONDITION',2,timeout=18000),operation('FINISH')])
    return validate_recipe({'version':1,'releaseSHA256':release,'romSHA256':rom,'model':'48k','format':'tap','timeoutFrames':20000,'operations':ops})

class LaunchSession:
    """One bounded operation per tick; acknowledgements reject stale sequences.

    Qualification tuple is supplied by the tested adapter/release registry, not
    by the authoring file. Errors/cancellation release keys immediately and ask
    the adapter to HOLD_GUEST; terminal cancellation awaits its acknowledgement.
    """
    def __init__(self,recipe,router,qualified=(),*,epoch):
        need(integer(epoch,1,0xffffffff),'launch epoch');self.epoch=epoch
        self.recipe=validate_recipe(recipe);self.router=router;self.qualified=frozenset(qualified)
        self.state='IDLE';self.guest='HELD';self.frame=0;self.started=0;self.index=0
        self.sequence=0;self.pending=None;self.wait=None;self.keys=set();self.commands=[];self.error=None

    def start(self,release,rom,model,format_name,guest='HELD'):
        need(self.state=='IDLE','session already started')
        need((release,rom,model,format_name)==identity(self.recipe) and identity(self.recipe) in self.qualified,'unqualified or mismatched launch')
        need(guest=='HELD','launch requires held guest')
        self.router.take('RECIPE');self.state='RUNNING';self.started=self.frame

    def _command(self,name,timeout,arg=0):
        need(self.sequence<0xffffffff,'sequence exhausted');self.sequence+=1
        command={'command':name,'epoch':self.epoch,'sequence':self.sequence,'arg':arg,'releaseSHA256':self.recipe['releaseSHA256'],
                 'romSHA256':self.recipe['romSHA256'],'model':self.recipe['model'],'format':self.recipe['format']}
        self.commands.append(command);self.pending={'command':command,'deadline':self.frame+timeout}

    def cancel(self,reason='CANCELED'):
        if self.state not in ('RUNNING',):return False
        self.error=reason;self.keys.clear();self.router.take('LIBRARY');self.pending=None;self.wait=None
        self.state='ABORTING';self.guest='UNKNOWN';self._command('HOLD_GUEST',120);return True

    def acknowledge(self,sequence,ok,guest,epoch):
        if not integer(epoch,1,0xffffffff) or epoch!=self.epoch or not integer(sequence,1,0xffffffff):return False
        if not self.pending or sequence!=self.pending['command']['sequence']:return False
        need(type(ok) is bool and guest in ('HELD','RUNNING','UNKNOWN'),'adapter acknowledgement')
        name=self.pending['command']['command'];expected='HELD' if name in ('HOLD_GUEST','CONFIGURE','MOUNT_MEDIA','RESTORE_SNAPSHOT') else 'RUNNING' if name in ('RELEASE_GUEST','TAPE_PLAY','TAPE_STOP') else self.guest
        if self.state=='ABORTING':
            self.pending=None;self.guest=guest if ok else 'UNKNOWN';self.state='CANCELED' if ok and guest=='HELD' and self.error=='CANCELED' else 'ERROR';return True
        if not ok or guest!=expected:self.cancel('ADAPTER_ERROR');return True
        self.pending=None;self.guest=guest;self.index+=1;return True

    def tick(self,conditions=None,*,epoch=None):
        signals={} if conditions is None else conditions
        need(isinstance(signals,dict) and all(k in CONDITIONS and type(v) is bool for k,v in signals.items()),'adapter conditions')
        if signals and (not integer(epoch,1,0xffffffff) or epoch!=self.epoch):signals={}
        self.frame+=1
        if self.state=='ABORTING':
            if self.frame>=self.pending['deadline']:self.pending=None;self.guest='UNKNOWN';self.state='ERROR';self.error='HOLD_TIMEOUT'
            return
        if self.state!='RUNNING':return
        if self.router.owner!='RECIPE':self.cancel('OWNERSHIP_LOST');return
        if self.frame-self.started>=self.recipe['timeoutFrames']:self.cancel('RECIPE_TIMEOUT');return
        if self.pending:
            if self.frame>=self.pending['deadline']:self.cancel('COMMAND_TIMEOUT')
            return
        if self.wait:
            kind,value,deadline=self.wait
            if kind=='frames' and self.frame>=deadline or kind=='condition' and signals.get(value,False):self.wait=None;self.index+=1
            elif kind=='condition' and self.frame>=deadline:self.cancel('CONDITION_TIMEOUT')
            return
        op=self.recipe['operations'][self.index];name=op['op']
        if name in COMMANDS:
            expected='HELD' if name in ('CONFIGURE','MOUNT_MEDIA','RESTORE_SNAPSHOT','RELEASE_GUEST') else 'RUNNING' if name in ('TAPE_PLAY','TAPE_STOP') else self.guest
            if self.guest!=expected:self.cancel('GUEST_STATE');return
            self._command(name,op['timeoutFrames'],op['arg']);return
        if name=='WAIT_FRAMES':self.wait=('frames',None,self.frame+op['arg']);return
        if name=='WAIT_CONDITION':self.wait=('condition',CONDITIONS[op['arg']],self.frame+op['timeoutFrames']);return
        if name in ('PRESS_KEYS','RELEASE_KEYS'):
            if self.guest!='RUNNING':self.cancel('GUEST_STATE');return
            if name=='PRESS_KEYS':self.keys.update(op['keys'])
            else:self.keys.difference_update(op['keys'])
            self.router.recipe_keys(self.keys);self.index+=1;return
        if name=='FAIL':self.cancel('RECIPE_FAIL:'+str(op['arg']));return
        if self.guest!='RUNNING' or self.keys:self.cancel('UNSAFE_FINISH');return
        self.router.take('GAME');self.state='COMPLETE'

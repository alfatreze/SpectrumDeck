"""Validated host reference for release presets and guest input ownership.

No guest hardware writes or durable storage. Frame time is supplied by caller.
"""
import copy
import re

BUTTONS=('UP','DOWN','LEFT','RIGHT','A','B','X','Y','L','R','START','SELECT')
JOYSTICK=('UP','DOWN','LEFT','RIGHT','FIRE')
OWNERS=('LIBRARY','RECIPE','GAME','LIVE_TRAY','BINDING_EDITOR','NATIVE_KEYBOARD')

def require(condition,message):
    if not condition:raise ValueError(message)

def integer(value,lo,hi):return type(value) is int and lo<=value<=hi

def targets(value):
    require(isinstance(value,dict) and set(value)=={'keys','joystick'},'target fields')
    keys=value['keys'];joy=value['joystick']
    require(isinstance(keys,list) and len(keys)<=8 and all(integer(k,0,39) for k in keys) and len(set(keys))==len(keys),'matrix keys')
    require(isinstance(joy,list) and len(joy)<=5 and all(j in JOYSTICK for j in joy) and len(set(joy))==len(joy),'joystick targets')
    require(keys or joy,'empty action')

def validate_profile(profile):
    require(isinstance(profile,dict) and set(profile)=={'version','id','name','releaseSHA256','joystickMode','actions','bindings','layers','escape'},'profile fields')
    require(profile['version']==1 and type(profile['version']) is int,'profile version')
    require(isinstance(profile['id'],str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',profile['id']),'profile id')
    require(isinstance(profile['name'],str) and 0<len(profile['name'].encode())<=64 and '\0' not in profile['name'],'profile name')
    require(profile['releaseSHA256'] is None or isinstance(profile['releaseSHA256'],str) and re.fullmatch('[0-9a-f]{64}',profile['releaseSHA256']),'release hash')
    require(profile['joystickMode'] in ('none','kempston','sinclair','cursor'),'joystick mode')
    require(integer(profile['layers'],1,8),'layer count')
    escape=profile['escape']
    require(isinstance(escape,dict) and set(escape)=={'buttons','holdFrames'},'escape fields')
    require(escape['buttons']==['START','SELECT'] or isinstance(escape['buttons'],list) and len(escape['buttons'])==1 and escape['buttons'][0] in BUTTONS,'escape buttons')
    require(integer(escape['holdFrames'],18,120),'escape hold: 18–120 frames')
    actions=profile['actions'];bindings=profile['bindings']
    require(isinstance(actions,list) and 0<len(actions)<=32 and isinstance(bindings,list) and len(bindings)<=32,'action/binding limits')
    ids=set()
    for action in actions:
        require(isinstance(action,dict) and set(action)=={'id','name','behavior','targets','frames','steps'},'action fields')
        require(isinstance(action['id'],str) and re.fullmatch('[a-zA-Z0-9_-]{1,32}',action['id']) and action['id'] not in ids,'action identity')
        ids.add(action['id'])
        require(isinstance(action['name'],str) and 0<len(action['name'].encode())<=32 and '\0' not in action['name'],'action name')
        behavior=action['behavior'];require(behavior in ('hold','pulse','toggle','sequence'),'action behavior')
        require(integer(action['frames'],1,120),'action duration')
        targets(action['targets'])
        steps=action['steps'];require(isinstance(steps,list) and len(steps)<=16,'sequence limit')
        require(bool(steps)==(behavior=='sequence'),'sequence behavior')
        duration=0
        for step in steps:
            require(isinstance(step,dict) and set(step)=={'targets','frames'},'sequence fields')
            targets(step['targets']);require(integer(step['frames'],1,120),'step duration');duration+=step['frames']
        require(duration<=600,'sequence duration')
        require(profile['joystickMode']!='none' or not action['targets']['joystick'] and all(not s['targets']['joystick'] for s in steps),'joystick mode disabled')
    occupied=set()
    for binding in bindings:
        require(isinstance(binding,dict) and set(binding)=={'buttons','layer','action'},'binding fields')
        buttons=binding['buttons']
        require(isinstance(buttons,list) and 1<=len(buttons)<=3 and all(b in BUTTONS for b in buttons) and len(set(buttons))==len(buttons),'binding buttons')
        require(integer(binding['layer'],0,profile['layers']-1) and binding['action'] in ids,'binding layer/action')
        key=(binding['layer'],tuple(sorted(buttons)));require(key not in occupied,'duplicate binding');occupied.add(key)
        require(not set(escape['buttons']).issubset(buttons),'reserved escape conflict')
    return copy.deepcopy(profile)

def duplicate_profile(profile,new_id,name):
    result=validate_profile(profile);result['id']=new_id;result['name']=name
    return validate_profile(result)

def resolve_profile(release_hash,fallback,curated=None,selected=None,override=None):
    require(isinstance(release_hash,str) and re.fullmatch('[0-9a-f]{64}',release_hash),'release hash')
    result=validate_profile(fallback)
    for profile in (curated,selected,override):
        if profile is not None:
            candidate=validate_profile(profile)
            require(candidate['releaseSHA256'] in (None,release_hash),'profile belongs to another release')
            result=candidate
    require(result['releaseSHA256'] in (None,release_hash),'fallback belongs to another release')
    return result

class InputRouter:
    """Source sets preserve overlapping holds; ownership transitions neutralize.

    Sequence/pulse scheduling uses frame counts, never wall-clock sleeps. Default
    escape's 18-frame threshold assumes 60 Hz; runtime must convert 300 ms using
    its actual UI cadence. Shell/nav and recipe paths remain caller-owned.
    """
    def __init__(self,profile):
        self.profile=validate_profile(profile);self.actions={a['id']:a for a in self.profile['actions']}
        self.owner='LIBRARY';self.layer=0;self.frame=0;self.sources={};self.running={}
        self.neutral_required=True;self.previous=set();self.binding_active=set()
        self.escape_started=None;self.pending={};self.escape_latched=False

    def take(self,owner):
        require(owner in OWNERS,'input owner');self.owner=owner
        self.sources.clear();self.running.clear();self.binding_active.clear();self.pending.clear()
        self.neutral_required=True;self.escape_started=None

    def set_layer(self,layer):
        require(integer(layer,0,self.profile['layers']-1),'layer')
        self.layer=layer;self.take(self.owner)

    def replace_profile(self,profile):
        candidate=validate_profile(profile)
        self.profile=candidate;self.actions={a['id']:a for a in candidate['actions']};self.layer=0;self.take(self.owner)

    def recipe_keys(self,keys):
        require(self.owner=='RECIPE','recipe input owner')
        require(isinstance(keys,(list,set,tuple)) and all(integer(k,0,39) for k in keys),'recipe keys')
        # Recipe owns the gate exclusively; physical/tray contributions were
        # neutralized by take(). Do not mix game input with loader keystrokes.
        self.sources.clear()
        if keys:self.sources['recipe']=(frozenset(keys),frozenset())

    def _target(self,source,target):
        self.sources[source]=(frozenset(target['keys']),frozenset(target['joystick']))

    def action(self,source,action_id,pressed=True):
        require(self.owner in ('GAME','LIVE_TRAY','NATIVE_KEYBOARD'),'guest input blocked')
        require(action_id in self.actions,'unknown action')
        require(isinstance(source,str) and 0<len(source)<=64,'source')
        action=self.actions[action_id];behavior=action['behavior']
        if not pressed:
            if behavior=='hold':self.sources.pop(source,None)
            return
        require(source in self.sources or source in self.running or len(set(self.sources)|set(self.running))<64,'source capacity')
        self.running.pop(source,None)
        if behavior=='toggle':
            if source in self.sources:self.sources.pop(source)
            else:self._target(source,action['targets'])
        elif behavior=='sequence':
            self._target(source,action['steps'][0]['targets']);self.running[source]=(action_id,0,self.frame+action['steps'][0]['frames'])
        else:
            self._target(source,action['targets'])
            if behavior=='pulse':self.running[source]=(action_id,-1,self.frame+action['frames'])

    def _advance(self):
        for source,(identity,index,end) in list(self.running.items()):
            if self.frame<end:continue
            action=self.actions[identity];index+=1
            if action['behavior']=='sequence' and index<len(action['steps']):
                step=action['steps'][index];self._target(source,step['targets']);self.running[source]=(identity,index,self.frame+step['frames'])
            else:self.sources.pop(source,None);self.running.pop(source,None)

    def update(self,buttons):
        buttons=set(buttons);require(buttons.issubset(BUTTONS),'physical button')
        self.frame+=1;self._advance();event=None
        if not buttons:self.escape_latched=False
        if self.owner not in ('GAME','NATIVE_KEYBOARD'):
            self.previous=buttons;return event
        if self.neutral_required:
            if not buttons:self.neutral_required=False
            self.previous=buttons;return event
        reserved=set(self.profile['escape']['buttons']);threshold=self.profile['escape']['holdFrames']
        both=reserved.issubset(buttons)
        if both and not self.escape_latched:
            if self.escape_started is None:self.escape_started=self.frame
            if self.frame-self.escape_started+1>=threshold:
                self.escape_latched=True;self.take('LIVE_TRAY');self.previous=buttons;return 'escape'
        else:self.escape_started=None
        forwarded=set(buttons)-reserved
        for button in reserved:
            if button in buttons:
                self.pending.setdefault(button,self.frame)
                if not both and self.frame-self.pending[button]+1>=threshold:forwarded.add(button)
            elif button in self.pending:
                # Preserve a short single press as a one-frame guest tap.
                if self.frame-self.pending[button]<threshold and not self.escape_latched:forwarded.add(button)
                self.pending.pop(button,None)
        if both:forwarded-=reserved
        active=set()
        # More specific chords take priority over constituent bindings.
        consumed=set()
        candidates=sorted(enumerate(self.profile['bindings']),key=lambda item:-len(item[1]['buttons']))
        for i,binding in candidates:
            required=set(binding['buttons'])
            if binding['layer']==self.layer and required.issubset(forwarded) and not required&consumed:
                active.add(i);consumed|=required
                if i not in self.binding_active:self.action(f'physical:{i}',binding['action'])
        for i in self.binding_active-active:self.action(f'physical:{i}',self.profile['bindings'][i]['action'],False)
        self.binding_active=active;self.previous=buttons;return event

    def matrix(self):
        rows=[0]*8
        for keys,_ in self.sources.values():
            for key in keys:rows[key//5]|=1<<(key%5)
        return rows

    def joystick(self):
        result=set()
        for _,joy in self.sources.values():result|=joy
        return result

    def close_tray(self):
        require(self.owner=='LIVE_TRAY','tray owner');self.take('GAME')

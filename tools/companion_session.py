"""Wire controller ownership, library requests and real host preset edits.

Machine commands are an outbox for a future adapter; no guest is emulated here.
"""
from input_profiles import InputRouter,validate_profile
from library_session import LibrarySession
from profile_store import EditSession

class CompanionSession:
    def __init__(self,catalog,profile,store,qualified_releases=()):
        self.library=LibrarySession(catalog,qualified_releases);self.router=InputRouter(profile)
        self.fallback=validate_profile(profile)
        if self.fallback['releaseSHA256'] is not None:raise ValueError('generic fallback required')
        self.store=store;self.editor=None;self.tray_index=0;self.nav_neutral=False;self.previous=set()

    def complete(self,sequence,result,guest_state):
        accepted=self.library.complete(sequence,result,guest_state)
        if accepted:
            self.router.take('GAME' if self.library.state=='GAME' else 'LIBRARY')
            self.nav_neutral=self.library.state!='GAME';self.previous=set()
        return accepted

    def edit_controls(self):
        release=self.library.release()
        if release is None:raise ValueError('no selected release')
        self.library.open_controls();self.router.take('BINDING_EDITOR')
        _,overrides=self.store.load()
        profile=self.router.profile if self.library.guest=='RUNNING' else overrides.get(release['sha256'],self.fallback)
        self.editor=EditSession(self.store,release['sha256'],profile)
        self.nav_neutral=True

    def apply_edit(self,profile):
        if not self.editor or self.library.state!='CONTROLS':raise ValueError('editor is not open')
        self.editor.apply(profile);self.library.dirty_controls=True

    def save_edit(self,fault=None):
        if not self.editor or self.library.state!='CONTROLS':raise ValueError('editor is not open')
        saved=self.editor.save(fault);self.library.controls_saved(saved)
        # Session-only edits still apply to this running session, never a disk claim.
        self.router.replace_profile(self.editor.current);return saved

    def _restore_owner(self):
        self.router.take('LIVE_TRAY' if self.library.state=='LIVE_TRAY' else 'LIBRARY')
        self.nav_neutral=True

    def update(self,buttons):
        buttons=set(buttons);pressed=buttons-self.previous;self.previous=buttons
        if self.library.state=='GAME':
            if self.router.update(buttons)=='escape':
                self.library.state='LIVE_TRAY';self.nav_neutral=True;self.tray_index=0
            return
        # Keep pulse/sequence scheduling alive while tray/editor owns navigation.
        self.router.update(buttons)
        if self.nav_neutral:
            if not buttons:self.nav_neutral=False;self.library.previous=set()
            return
        state=self.library.state
        if state=='LIVE_TRAY':
            actions=self.router.profile['actions']
            if 'DOWN' in pressed:self.tray_index=min(len(actions)-1,self.tray_index+1)
            elif 'UP' in pressed:self.tray_index=max(0,self.tray_index-1)
            if 'B' in pressed:
                self.router.close_tray();self.library.state='GAME'
            elif 'Y' in pressed:self.edit_controls()
            elif 'START' in pressed:
                self.router.take('LIBRARY');self.library.stop_to_library();self.nav_neutral=True
            elif 'A' in pressed:
                action=actions[self.tray_index];source='tray:'+action['id']
                if action['behavior']=='hold' and source in self.router.sources:self.router.action(source,action['id'],False)
                else:self.router.action(source,action['id'])
            return
        if state=='CONTROLS':
            if 'START' in pressed:self.save_edit()
            elif 'B' in pressed:
                self.library.back()
                if self.library.state!='CONFIRM_DISCARD':self._restore_owner()
            return
        if state=='CONFIRM_DISCARD':
            if 'A' in pressed:
                self.editor.cancel();self.router.replace_profile(self.editor.current);self.library.discard_controls(True);self._restore_owner()
            elif 'B' in pressed:self.library.discard_controls(False)
            return
        if state in ('LIBRARY','DETAILS') and 'Y' in pressed:self.edit_controls();return
        self.library.update(buttons)
        if self.library.state=='LOADING' and state!='LOADING':
            request=self.library.pending['request']
            if request['command']=='PLAY':
                _,overrides=self.store.load();self.router.replace_profile(overrides.get(request['releaseSHA256'],self.fallback))
            self.router.take('RECIPE')
        elif state=='CONFIRM_STOP' and self.library.state=='GAME':self.router.take('GAME')

    def guest_inputs(self):
        return {'matrix':self.router.matrix(),'joystick':sorted(self.router.joystick())}

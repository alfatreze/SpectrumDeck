"""Controller/state reference for the shell; no hardware or filesystem writes."""
import copy
from input_profiles import BUTTONS

class LibrarySession:
    def __init__(self,catalog,qualified_releases=(),operation_timeout=600):
        if type(operation_timeout) is not int or operation_timeout<1:raise ValueError('operation timeout')
        self.operation_timeout=operation_timeout
        self.catalog=copy.deepcopy(catalog);self.qualified=set(qualified_releases)
        self.state='LIBRARY' if catalog['games'] else 'EMPTY';self.filter='ALL';self.query=''
        self.favorites=set();self.recent=[];self.selected_id=catalog['games'][0]['id'] if catalog['games'] else None
        self.release_index=0;self.notice=None;self.guest='HELD';self.pending=None;self.sequence=0;self.commands=[]
        self.frame=0;self.previous=set();self.direction=None;self.direction_start=0
        self.return_state='LIBRARY';self.dirty_controls=False

    def visible(self):
        games=self.catalog['games']
        if self.filter=='FAVORITES':games=[g for g in games if g['id'] in self.favorites]
        if self.filter=='RECENT':
            order={identity:i for i,identity in enumerate(self.recent)}
            games=sorted((g for g in games if g['id'] in order),key=lambda g:order[g['id']])
        query=self.query.casefold()
        return [g for g in games if query in g['title'].casefold()]

    def selected(self):return next((g for g in self.visible() if g['id']==self.selected_id),None)

    def _selection(self):
        games=self.visible()
        if self.selected() is None:self.selected_id=games[0]['id'] if games else None
        game=self.selected();self.release_index=game['defaultRelease'] if game else 0

    def set_filter(self,filter_name):
        if filter_name not in ('ALL','FAVORITES','RECENT'):raise ValueError('filter')
        self.filter=filter_name;self._selection()

    def search(self,text):
        if not isinstance(text,str) or len(text.encode())>64 or '\0' in text:raise ValueError('search text')
        self.query=text;self._selection()

    def refresh(self,catalog):
        # Selection uses stable game identity across reorder/publication refresh.
        if self.pending:raise ValueError('refresh during operation')
        self.catalog=copy.deepcopy(catalog);self._selection()
        if self.state in ('LIBRARY','EMPTY'):self.state='LIBRARY' if self.catalog['games'] else 'EMPTY'

    def toggle_favorite(self):
        if self.selected_id is None:return
        if self.selected_id in self.favorites:self.favorites.remove(self.selected_id)
        else:self.favorites.add(self.selected_id)
        self._selection()

    def page(self):
        games=self.visible();index=next((i for i,g in enumerate(games) if g['id']==self.selected_id),0);first=index//5*5
        return {'first':first,'total':len(games),'selected':index-first if games else None,'rows':copy.deepcopy(games[first:first+5])}

    def release(self):
        game=self.selected()
        if not game:return None
        return self.catalog['releases'][game['firstRelease']+self.release_index]

    def move(self,delta):
        if self.state=='RELEASES':
            game=self.selected()
            if game:self.release_index=max(0,min(game['releaseCount']-1,self.release_index+delta))
        elif self.state=='LIBRARY':
            games=self.visible()
            if games:
                index=next((i for i,g in enumerate(games) if g['id']==self.selected_id),0)
                self.selected_id=games[max(0,min(len(games)-1,index+delta))]['id'];self.release_index=self.selected()['defaultRelease']

    def _request(self,command,release=None):
        if self.pending:raise ValueError('operation already pending')
        if self.sequence==0xffffffff:raise ValueError('operation sequence exhausted')
        self.sequence+=1;request={'command':command,'sequence':self.sequence}
        if release:request['releaseSHA256']=release['sha256']
        self.pending={'request':request,'origin':self.state,'started':self.frame,'canceling':False}
        self.commands.append(copy.deepcopy(request));self.state='LOADING';self.notice=None
        return request

    def play(self):
        release=self.release()
        if not release:return None
        if release['formatId']==0 or release['sha256'] not in self.qualified:
            self.state='DETAILS';self.notice='Automatic launch unavailable. Use Advanced/native mode.';return None
        if self.guest!='HELD':raise ValueError('launch requires held guest')
        return self._request('PLAY',release)

    def boot_native(self):
        if self.guest!='HELD':raise ValueError('native boot requires held guest')
        return self._request('BOOT_NATIVE')

    def cancel_operation(self):
        if not self.pending:return None
        if not self.pending['canceling']:
            self.pending['canceling']=True
            request={'command':'CANCEL','sequence':self.pending['request']['sequence']}
            self.commands.append(request);self.notice='Canceling; waiting for machine acknowledgement.';return request
        return None

    def complete(self,sequence,result,guest_state):
        if not self.pending or sequence!=self.pending['request']['sequence']:return False
        if result not in ('OK','ERROR','CANCELED') or guest_state not in ('HELD','RUNNING','UNKNOWN'):raise ValueError('adapter result')
        command=self.pending['request']['command'];canceling=self.pending['canceling']
        # A successful old launch completion cannot resolve a requested cancellation.
        if canceling and result=='OK':return False
        if result=='OK' and ((command in ('PLAY','BOOT_NATIVE') and guest_state!='RUNNING') or (command=='HOLD_GUEST' and guest_state!='HELD')):raise ValueError('inconsistent adapter completion')
        self.pending=None;self.guest=guest_state
        if result=='OK' and command in ('PLAY','BOOT_NATIVE'):
            self.state='GAME'
            if command=='PLAY':self.recent=[self.selected_id]+[g for g in self.recent if g!=self.selected_id];self.recent=self.recent[:64]
        elif guest_state=='HELD' and result in ('OK','CANCELED'):self.state='LIBRARY' if self.catalog['games'] else 'EMPTY'
        else:self.state='ERROR';self.notice='Machine operation failed; guest state: '+guest_state.lower()
        return True

    def stop_to_library(self,confirmed=False):
        if self.guest!='RUNNING':raise ValueError('guest is not running')
        if not confirmed:self.state='CONFIRM_STOP';return None
        return self._request('HOLD_GUEST')

    def open_controls(self):
        self.return_state=self.state;self.state='CONTROLS';self.dirty_controls=False

    def back(self):
        if self.state=='LOADING' or self.state=='ERROR' and self.pending:return self.cancel_operation()
        if self.state=='CONTROLS' and self.dirty_controls:self.state='CONFIRM_DISCARD';return None
        if self.state=='CONFIRM_DISCARD':self.state='CONTROLS';return None
        if self.state=='CONTROLS':self.state=self.return_state
        elif self.state=='CONFIRM_STOP':self.state='GAME'
        elif self.state=='RELEASES':self.state='DETAILS'
        elif self.state in ('DETAILS','ADVANCED','HELP'):self.state='LIBRARY' if self.catalog['games'] else 'EMPTY'

    def discard_controls(self,confirmed):
        if self.state!='CONFIRM_DISCARD':raise ValueError('discard confirmation is not open')
        if confirmed:self.dirty_controls=False;self.state=self.return_state
        else:self.state='CONTROLS'

    def controls_saved(self,saved):
        if self.state!='CONTROLS':raise ValueError('controls are not open')
        self.dirty_controls=not saved;self.notice='Saved' if saved else 'Session only'

    def update(self,buttons):
        buttons=set(buttons)
        if not buttons.issubset(BUTTONS):raise ValueError('button')
        self.frame+=1;pressed=buttons-self.previous;self.previous=buttons
        if self.pending and self.frame-self.pending['started']>=self.operation_timeout:
            self.state='ERROR';self.guest='UNKNOWN';self.notice='Machine response timed out. Await cancellation or status recovery.'
        direction='DOWN' if 'DOWN' in buttons and 'UP' not in buttons else 'UP' if 'UP' in buttons and 'DOWN' not in buttons else None
        if direction!=self.direction:self.direction=direction;self.direction_start=self.frame;repeat=bool(direction)
        else:
            age=self.frame-self.direction_start;repeat=bool(direction) and age>=18 and (age-18)%4==0
        if repeat:self.move(1 if direction=='DOWN' else -1)
        # Back takes precedence; one pressed activation cannot also launch/edit.
        if 'B' in pressed:return self.back()
        if self.state=='LIBRARY':
            if 'X' in pressed:self.state='DETAILS'
            elif 'Y' in pressed:self.open_controls()
            elif 'START' in pressed:self.state='ADVANCED'
            elif 'SELECT' in pressed:self.state='HELP'
            elif 'A' in pressed:return self.play()
        elif self.state=='DETAILS':
            if 'Y' in pressed:self.open_controls()
            elif 'X' in pressed:self.toggle_favorite()
            elif 'R' in pressed:self.state='RELEASES'
            elif 'A' in pressed:return self.play()
        elif self.state=='RELEASES' and 'A' in pressed:self.state='DETAILS'
        elif self.state=='CONFIRM_STOP' and 'A' in pressed:return self.stop_to_library(True)
        elif self.state=='ADVANCED' and 'A' in pressed:return self.boot_native()
        return None

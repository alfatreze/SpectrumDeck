const p=await figma.getNodeByIdAsync(ledger.pages.Design);await figma.setCurrentPageAsync(p);
const createdNodeIds=[],mutatedNodeIds=[],screens={},routes=[];
// Native NAVIGATE destinations must be top-level frames. Preserve the annotated
// board layout with transparent fixed-size slots, and put canonical screens above it.
for(const [key,id] of Object.entries({...ledger.screens,...ledger.stateScreens})){
 const s=await figma.getNodeByIdAsync(id);screens[key]=s;
 if(s.parent!==p){const parent=s.parent;const index=parent.children.indexOf(s);const tr=s.absoluteTransform;const slot=figma.createFrame();slot.name='Layout slot / '+key;slot.resize(320,240);slot.fills=[];parent.insertChild(index,slot);p.appendChild(s);s.x=tr[0][2];s.y=tr[1][2];createdNodeIds.push(slot.id);mutatedNodeIds.push(s.id,parent.id);}
}
const action=k=>({type:'NODE',destinationId:screens[k].id,navigation:'NAVIGATE',transition:null});
async function link(n,destination,label){if(!n)throw new Error('Missing source '+label);await n.setReactionsAsync([{trigger:{type:'ON_CLICK'},actions:[action(destination)]}]);mutatedNodeIds.push(n.id);routes.push({source:n.id,destination:screens[destination].id,label});}
function row(key,label){return screens[key].findOne(n=>n.type==='INSTANCE'&&n.findOne(t=>t.type==='TEXT'&&t.name==='Label'&&t.characters===label));}
async function r(key,label,destination){await link(row(key,label),destination,key+' / '+label);}
async function hot(key,label,x,w,dest,y=211){const s=screens[key];const n=figma.createRectangle();n.name='Prototype / '+label;n.resize(w,16);n.fills=[{type:'SOLID',color:{r:0,g:0,b:0},opacity:0}];s.appendChild(n);n.x=x;n.y=y;createdNodeIds.push(n.id);await link(n,dest,key+' / '+label);}
async function keys(key,mapping){const s=screens[key];const reactions=Object.entries(mapping).map(([code,dest])=>({trigger:{type:'ON_KEY_DOWN',device:'KEYBOARD',keyCodes:[Number(code)]},actions:[action(dest)]}));await s.setReactionsAsync([...s.reactions.filter(r=>r.trigger?.type!=='ON_KEY_DOWN'),...reactions]);mutatedNodeIds.push(s.id);for(const[code,dest]of Object.entries(mapping))routes.push({source:s.id,destination:screens[dest].id,label:key+' / key '+code});}
await r('library','Manic Miner','loading');
await link(screens.library.findOne(n=>n.name==='Selected cover / original demo art'),'details','Library / cover details');
await hot('library','A Play',12,43,'loading');await hot('library','X Details',58,55,'details');await hot('library','Y Controls',120,65,'presets');
await hot('library','Start Menu',12,60,'menu',223);await hot('library','Select Help',75,70,'help',223);
await keys('library',{13:'loading',88:'details',89:'presets',32:'menu',72:'help'});
await hot('details','A Play',12,42,'loading');await hot('details','Y Controls',59,65,'presets');await hot('details','B Back',132,49,'library');
await keys('details',{13:'loading',89:'presets',27:'library'});
await r('presets','QAOP + Space','details');await r('presets','My copy','controls');await r('presets','Create new preset','controls');
await hot('presets','X Copy & edit',48,91,'copy');await keys('presets',{13:'details',88:'copy',27:'library'});
await r('copy','Create copy','controls');await r('copy','Keep original','presets');await keys('copy',{13:'controls',27:'presets'});
await r('controls','Move up','binding');await hot('controls','A Edit',12,43,'binding');await hot('controls','X Add action',57,78,'add-action');await hot('controls','Start Save',137,70,'saving');
await keys('controls',{13:'binding',88:'add-action',32:'saving',27:'presets'});
await r('binding','Physical button','capture');await r('binding','Spectrum key','keys');await r('binding','Behaviour','behaviour');await keys('binding',{13:'capture',32:'controls',27:'controls'});
await r('add-action','Name','name-action');await r('add-action','Spectrum key','keys');await r('add-action','Behaviour','behaviour');await r('add-action','Physical binding','capture');await keys('add-action',{13:'name-action',32:'controls',27:'controls'});
await r('capture','Use button A','binding');await keys('capture',{13:'binding',27:'binding'});
await link(screens.keys.findOne(n=>n.name==='Key / Q'),'binding','Key picker / chosen Q');await keys('keys',{13:'binding',32:'binding',27:'binding'});
await r('behaviour','Pulse','binding');await r('behaviour','Hold / release','binding');await r('behaviour','Toggle','binding');await r('behaviour','Sequence','sequence');await keys('behaviour',{13:'binding',27:'binding'});
await keys('sequence',{32:'binding',27:'binding'});await hot('sequence','Start Apply',140,74,'binding');
await keys('name-action',{32:'add-action',27:'add-action'});await hot('name-action','Start Accept',112,87,'add-action');
await r('conflict','Choose another button','capture');await r('conflict','Cancel binding','controls');await keys('conflict',{13:'capture',27:'controls'});
await keys('saving',{13:'saved'});await link(screens.saving.findOne(n=>n.name==='Save phase'),'saved','Saving / inspect verified result');
await r('saved','Back to controls','controls');await keys('saved',{13:'controls',27:'controls'});
await r('save-error','Retry save','saving');await r('save-error','Keep session changes','controls');await r('save-error','Back to controls','controls');await keys('save-error',{13:'saving',27:'controls'});
await link(screens.loading.findOne(n=>n.name==='Phase'),'game','Loading / inspect successful outcome');await keys('loading',{13:'game',27:'cancel-wait'});
await keys('cancel-wait',{13:'library'});await r('load-error','Retry','loading');await r('load-error','Open native Spectrum','native');await r('load-error','Back to library','library');
await link(screens.game,'actions','Gameplay / open action tray');await keys('game',{27:'actions'});
await hot('actions','B Back to game',60,92,'game',195);await hot('actions','X Controls',154,92,'live-controls',195);await hot('actions','Y Library',22,143,'stop',217);await keys('actions',{27:'game',88:'live-controls',89:'stop'});
await r('live-controls','Move up','live-binding');await keys('live-controls',{13:'live-binding',27:'actions'});
await keys('live-binding',{32:'live-controls',27:'live-controls'});
await r('stop','Keep playing','game');await r('stop','Stop and open library','library');await keys('stop',{13:'game',27:'game'});
await r('advanced','Boot Spectrum','native');await r('advanced','Model: 48K','restart');await r('advanced','Keyboard & media','media');await r('advanced','Video & sound','settings');await r('advanced','Diagnostics','diagnostics');await keys('advanced',{13:'native',27:'library'});
await keys('native',{27:'media'});await hot('native','Keyboard & media',12,240,'media');await r('media','Open keyboard','keyboard');await keys('media',{13:'keyboard',27:'native'});await keys('keyboard',{27:'native'});await hot('keyboard','B Back',130,58,'native');
await keys('settings',{27:'advanced'});await keys('diagnostics',{27:'advanced'});await r('restart','Keep current model','advanced');await r('restart','Restart as 128K','native');await keys('restart',{13:'advanced',27:'advanced'});
await r('menu','Collections','empty-filter');await r('menu','Reading size','large-library');await r('menu','Advanced','advanced');await r('menu','Back to library','library');await keys('menu',{27:'library'});
await keys('help',{27:'library'});await hot('help','B Library',12,120,'library');await r('large-library','Manic Miner','loading');await keys('large-library',{13:'loading',72:'help',27:'library'});
await r('release','48K tape / TAP','loading');await keys('release',{13:'loading',27:'details'});
await r('empty','Advanced','advanced');await r('empty-filter','Show all games','library');await r('empty-filter','Back','library');await r('catalog-error','Use previous library','library');await r('catalog-error','Advanced','advanced');
await r('recovery','Back to library','library');await keys('recovery',{13:'library',27:'library'});await keys('unknown',{13:'native',89:'presets',27:'library'});
p.flowStartingPoints=[{nodeId:screens.library.id,name:'SpectrumDeck / Library'},{nodeId:screens.controls.id,name:'SpectrumDeck / Controls'},{nodeId:screens.advanced.id,name:'SpectrumDeck / Advanced'},{nodeId:screens.actions.id,name:'SpectrumDeck / Live actions'}];mutatedNodeIds.push(p.id);
return {createdNodeIds,mutatedNodeIds,routes,startingPoints:p.flowStartingPoints,screenCount:Object.keys(screens).length};

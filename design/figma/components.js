const page=await figma.getNodeByIdAsync(ledger.pages.Components);await figma.setCurrentPageAsync(page);
if(page.children.length)throw new Error('Components page is already populated; reconcile by ledger.');
const masters=board(page,'SpectrumDeck / Component masters','SpectrumDeck / editable foundations','Edit these masters to update every screen. Native UI uses 320×240 logical pixels; no gradients, shadows or touch assumptions.',120,120,1400);
const paletteRow=stack(masters,'Palette specimens',1336,'HORIZONTAL',24);
for(const name of ['ink','paper','muted','red','yellow','green','cyan','blue']){const cell=stack(paletteRow,'Token / '+name,140);rect(cell,'Bound colour',140,56,name);text(cell,'Token label',name,'body-bold');}
const sig=component(masters,'Signature / four bands',26,12);
const mark=track(figma.createNodeFromSvg('<svg width="26" height="12" viewBox="0 0 26 12" xmlns="http://www.w3.org/2000/svg"><path d="M0 12L6 0H11L5 12Z" fill="#FF514B"/><path d="M5 12L11 0H16L10 12Z" fill="#EFD347"/><path d="M10 12L16 0H21L15 12Z" fill="#57B879"/><path d="M15 12L21 0H26L20 12Z" fill="#48BBCE"/></svg>'));sig.appendChild(mark);mark.x=0;mark.y=0;const bands=mark.findAllWithCriteria({types:['VECTOR']});bands.forEach((v,i)=>{createdNodeIds.push(v.id);fill(v,['red','yellow','green','cyan'][i]);});components.Signature=sig;
text(masters,'Header section','01 / Section headers','title');
const heads=[];
for(const [section,token,dark,title]of [['Library','red',true,'SpectrumDeck'],['Details','blue',false,'Manic Miner'],['Controls','yellow',false,'Controls'],['Advanced','green',false,'Advanced'],['Recovery','red',false,'Spectrum ROM needed'],['Launching','red',true,'Launching'],['Keyboard','green',false,'Spectrum keyboard']]){
 const c=component(masters,'Section='+section,320,36);fill(c,dark?'ink':'paper');if(section!=='Library')rect(c,'Chapter rail',4,36,token);
 const name=text(c,'Title',title,'heading',section==='Library'?'red':dark?'paper':'ink');name.x=12;name.y=7;property(c,name,'Title',title);
 rect(c,'Header rule',296,1,dark?'muted':'ink',12,35);
 const m=track(sig.createInstance());c.appendChild(m);m.x=282;m.y=11;components['Header/'+section]=c;heads.push(c);
}
variants(masters,'Header',heads,3);
text(masters,'Row section','02 / Controller focus rows','title');
const rows=[];
for(const width of ['Full','Library'])for(const theme of ['Paper','Dark'])for(const state of ['Default','Focus']){
 const focus=state==='Focus',dark=theme==='Dark',w=width==='Full'?296:205;
 const c=component(masters,'Width='+width+', Theme='+theme+', State='+state,w,26);c.layoutMode='HORIZONTAL';c.primaryAxisSizingMode='FIXED';c.counterAxisSizingMode='FIXED';c.counterAxisAlignItems='CENTER';c.setBoundVariable('paddingLeft',vars['spacing/inset']);c.setBoundVariable('paddingRight',vars['spacing/inset']);c.setBoundVariable('itemSpacing',vars['spacing/sm']);c.clipsContent=true;
 if(focus)fill(c,dark?'paper':'ink');
 const label=text(c,'Label','Manic Miner',focus?'body-bold':'body',focus?(dark?'ink':'paper'):(dark?'paper':'ink'),width==='Full'?178:181);label.layoutSizingHorizontal='FILL';property(c,label,'Label','Manic Miner');
 const value=text(c,'Value','', 'hint',focus?(dark?'ink':'paper'):(dark?'muted':'ink'),64);value.textAlignHorizontal='RIGHT';value.visible=width==='Full';property(c,value,'Value','');
 if(focus){const rail=rect(c,'Focus marker',3,26,'red');rail.layoutPositioning='ABSOLUTE';rail.x=0;rail.y=0;}
 components['Row/'+width+'/'+theme+'/'+state]=c;rows.push(c);
}
variants(masters,'Menu row',rows,4);
text(masters,'Mapping section','03 / Physical controls → Spectrum assignment','title');
const mappings=[];
for(const state of ['Default','Focus']){
const focus=state==='Focus',c=component(masters,'State='+state,296,26);c.layoutMode='HORIZONTAL';c.primaryAxisSizingMode='FIXED';c.counterAxisSizingMode='FIXED';c.counterAxisAlignItems='CENTER';c.setBoundVariable('paddingLeft',vars['spacing/inset']);c.setBoundVariable('paddingRight',vars['spacing/inset']);c.setBoundVariable('itemSpacing',vars['spacing/sm']);if(focus)fill(c,'ink');
const label=text(c,'Label','Move up',focus?'body-bold':'body',focus?'paper':'ink',92);property(c,label,'Label','Move up');rect(c,'Cyan assignment leader',24,1,'cyan');const value=text(c,'Value','D-pad ↑ → Q','hint',focus?'paper':'ink',128);property(c,value,'Value','D-pad ↑ → Q');
if(focus){const rail=rect(c,'Focus marker',3,26,'yellow');rail.layoutPositioning='ABSOLUTE';rail.x=0;rail.y=0;}components['Mapping/'+state]=c;mappings.push(c);
}variants(masters,'Control mapping',mappings,2);
const feet=[];
for(const theme of ['Paper','Dark']){const dark=theme==='Dark',c=component(masters,'Theme='+theme,296,28);rect(c,'Footer rule',296,1,dark?'muted':'ink');const a=atText(c,'Primary','A Play    X Details    Y Controls',0,4,'hint',dark?'paper':'ink');property(c,a,'Primary',a.characters);const b=atText(c,'Secondary','Start Menu    Select Help',0,16,'micro',dark?'muted':'ink');property(c,b,'Secondary',b.characters);components['Footer/'+theme]=c;feet.push(c);}variants(masters,'Controller hints',feet,2);
text(masters,'Cover section','04 / Original illustrative cover artwork','title');
const covers=[];
for(const [i,name]of ['MINER','WILLY','WULF','ESCAPE','FILE'].entries()){
 const token=['yellow','cyan','green','red','blue'][i],c=component(masters,'Title='+name,80,104);fill(c,'ink');rect(c,'Top band',72,4,token,4,4);const title=atText(c,'Cover title',name,8,10,'hint','paper');title.fontName={family:'Arimo',style:'Bold'};property(c,title,'Title',name);
 const triangle=track(figma.createNodeFromSvg('<svg width="62" height="41" viewBox="0 0 62 41" xmlns="http://www.w3.org/2000/svg"><path d="M0 41L29 0L62 41Z" fill="#EFD347"/></svg>'));c.appendChild(triangle);triangle.x=9;triangle.y=35;const vectors=triangle.findAllWithCriteria({types:['VECTOR']});for(const v of vectors){createdNodeIds.push(v.id);fill(v,token);}rect(c,'Figure body',17,17,'ink',31,60);rect(c,'Figure head',9,9,'paper',35,51);rect(c,'Lower band',64,2,token,8,86);const demo=atText(c,'Illustration label','DEMO ART',8,90,'micro','paper');demo.fontSize=8;components['Cover/'+i]=c;covers.push(c);
}variants(masters,'Illustrative cover',covers,5);
const game=component(masters,'Guest / illustrative canvas',320,240);fill(game,'ink');
for(let i=0;i<12;i++)rect(game,'Blue platform '+i,22,8,'blue',i*29,125+(i%3)*14);
for(let i=0;i<5;i++)rect(game,'Green platform '+i,39,7,'green',30+i*56,185);
rect(game,'Player body',8,16,'paper',145,163);rect(game,'Player head',14,8,'yellow',142,157);rect(game,'Bottom band',320,13,'blue',0,227);components.Game=game;
const key=component(masters,'Spectrum key',32,24);fill(key,'ink');const kt=atText(key,'Key','Q',0,4,'body-bold','paper',32);kt.textAlignHorizontal='CENTER';property(key,kt,'Key','Q');components.Keycap=key;
const sample=board(page,'SpectrumDeck / Component examples','Shared pieces','Instances below stay connected to the masters at left.',1640,120,640);
inst(sample,'Header/Controls','Controls header',0,0,{Title:'Controls'});inst(sample,'Mapping/Focus','Selected binding',0,0,{Label:'Move up',Value:'D-pad ↑ → Q'});inst(sample,'Mapping/Default','Unselected binding',0,0,{Label:'Jump',Value:'A → Space'});inst(sample,'Row/Full/Paper/Focus','Focused menu row',0,0,{Label:'Boot Spectrum',Value:'48K'});inst(sample,'Footer/Paper','Footer',0,0,{Primary:'A Edit    X Add action    Start Save',Secondary:''});
const cr=stack(sample,'Cover examples',576,'HORIZONTAL',24);for(let i=0;i<5;i++)inst(cr,'Cover/'+i,'Editable cover '+i,0,0);
text(sample,'Typography heading','Printed clarity. Controller simplicity.','heading','ink',576);text(sample,'Typography body','Body / 12 px with 16 px line height. Essential reading stays ink on paper or paper on ink.','body','ink',576);text(sample,'Typography hint','Controller hints / 10 px; larger-text Help is provided.','hint','ink',576);
return {...ids(),components:Object.fromEntries(Object.entries(components).map(([k,c])=>[k,c.id])),componentSets:masters.findAllWithCriteria({types:['COMPONENT_SET']}).map(n=>({id:n.id,name:n.name,variants:n.children.length})),boards:{masters:masters.id,specimen:sample.id},variableBindings:masters.findAllWithCriteria({types:['TEXT','RECTANGLE']}).filter(n=>Object.keys(n.boundVariables).length).length};

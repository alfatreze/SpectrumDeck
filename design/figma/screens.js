const page=await figma.getNodeByIdAsync(ledger.pages.Design);await figma.setCurrentPageAsync(page);
if(page.children.length)throw new Error('Design page is populated; reconcile from ledger.');
const b=board(page,'SpectrumDeck / Core UI','SpectrumDeck / core interface','Ten screens from the approved proposal. Each device frame is 320×240. Text, cover art and controls are editable; shared instances connect to Components.',120,120,1800);b.placeholder=true;
const screens={},hotspots={};
const definitions=[
['library','01 / Library','D-pad selects. A Play; X Details; Y Controls. Unknown files stay visible.',p=>{
 const s=screen(p,'Library','All games');header(s,'SpectrumDeck','Library');
 atText(s,'Collection / selected','ALL',12,40,'hint','paper');atText(s,'Collection / recent','Recent',47,40,'hint','muted');atText(s,'Collection / favourites','Favourites',95,40,'hint','muted');atText(s,'Library position','1 / 5',272,40,'hint','paper');
 inst(s,'Cover/0','Selected cover / original demo art',12,63);atText(s,'Release caption','Release selected',12,174,'hint','paper');atText(s,'Catalog qualification','Demo catalog',12,192,'micro','muted');
 const rows=['Manic Miner','Jet Set Willy','Sabre Wulf','The Great Escape','Unidentified file'].map((n,i)=>menuRow(s,62+i*28,n,'',i===0,true,205));
 hotspots.play=rows[0].id;
 // Footer supplies the visual hints; its own label becomes the click target.
 footer(s,'A Play    X Details    Y Controls',true,'Start Menu    Select Help');return s;
}],
['details','02 / Title details','Release, format, recipe and controls. Metadata is illustrative; hardware qualification is explicit.',p=>{
 const s=screen(p,'Details','Manic Miner','blue');header(s,'Manic Miner','Details');atText(s,'Release description','Selected release · demo metadata',12,41,'hint');inst(s,'Cover/0','Release cover',12,63);atText(s,'Model / format','48K / Tape',106,64,'title');atText(s,'Launch behaviour','No keyboard entry',106,86,'hint');atText(s,'Tape duration note','Tape loading takes time',106,105,'hint');rect(s,'Metadata divider',190,1,'blue',106,127);atText(s,'Controls heading','Controls',106,134,'body-bold');atText(s,'Selected preset','QAOP + Space',106,151,'body');atText(s,'Favourite status','Favourite: No',106,174,'hint');atText(s,'Compatibility qualification','Recipe badge requires hardware testing.',12,191,'hint');footer(s,'A Play    Y Controls    B Back');return s;
}],
['controls','03 / Controls','Edit a user copy. Curated original stays intact. Start saves only after persistence verification.',p=>{
 const s=screen(p,'Controls','My copy','yellow');header(s,'Controls','Controls');atText(s,'Preset','QAOP + Space / My copy',12,41,'body-bold');atText(s,'Save status','Unsaved',254,41,'hint');
 const names=['Move up','Move down','Move left','Move right','Jump'],values=['D-pad ↑ → Q','D-pad ↓ → A','D-pad ← → O','D-pad → → P','A → Space'];names.forEach((n,i)=>{const r=inst(s,'Mapping/'+(i===0?'Focus':'Default'),n,12,61+i*26,{Label:n,Value:values[i]});if(i===0)hotspots.binding=r.id;});atText(s,'Original preserved','Curated original kept unchanged.',12,193,'hint');footer(s,'A Edit    X Add action    Start Save');return s;
}],
['binding','04 / Edit binding','Choose input, guest assignment and behaviour. Preview never injects keys into a game.',p=>{
 const s=screen(p,'Binding','Jump','yellow');header(s,'Edit action','Controls');atText(s,'Action','Jump',12,40,'title');atText(s,'Step counter','1 of 3',245,42,'hint');menuRow(s,66,'Physical button','A',true);menuRow(s,96,'Spectrum key','Space');menuRow(s,126,'Behaviour','Pulse');rect(s,'Preview leader',58,1,'cyan',30,169);inst(s,'Keycap','Preview key',91,158,{Key:'SPACE'},54);atText(s,'Preview state','Preview only',159,164,'hint');atText(s,'Escape protection','Reserved menu chord is protected.',12,192,'hint');footer(s,'A Choose    Start Apply    B Cancel');return s;
}],
['actions','05 / Actions — live','Game keeps running. D-pad focuses; A sends a named action. Library requires confirmation.',p=>{
 const s=screen(p,'Actions','Game running');inst(s,'Game','Illustrative guest frame',0,0);const tray=frame(s,'Opaque live action tray',296,139,'ink');tray.x=12;tray.y=12;rect(tray,'Chapter marker',3,139,'yellow');atText(tray,'Tray title','Actions',12,3,'heading','paper');atText(tray,'Live status','Game running',193,9,'hint','paper');rect(tray,'Tray divider',272,1,'muted',12,32);
 for(const[i,n]of ['Jump','Start game','Inventory'].entries()){const r=menuRow(tray,40+i*28,n,'Pulse',i===0,true);r.resize(272,26);r.x=12;}
 rect(s,'Opaque instructions',296,43,'ink',12,195);atText(s,'Send / return / edit','A Send    B Back to game    X Controls',22,201,'hint','paper');hotspots.stop=atText(s,'Stop request','Y Library (stops game)',22,219,'hint','paper').id;return s;
}],
['advanced','06 / Advanced','Boot the actual Spectrum. Configuration is explicit; changes to a running model require restart.',p=>{
 const s=screen(p,'Advanced','Original machine','green');header(s,'Advanced','Advanced');atText(s,'Context','Explore the original machine.',12,42,'hint');const rows=['Boot Spectrum','Model: 48K','Keyboard & media','Video & sound','Diagnostics'].map((n,i)=>menuRow(s,64+i*27,n,'',i===0));hotspots.native=rows[0].id;hotspots.media=rows[2].id;hotspots.settings=rows[3].id;footer(s,'A Open    B Library');return s;
}],
['loading','07 / Tape loading','Tape time is real. Progress only appears when measurable; cancel is adapter-qualified.',p=>{
 const s=screen(p,'Loading','Tape playback');header(s,'Launching','Launching');atText(s,'Game title','Manic Miner',12,50,'heading','paper');atText(s,'Phase','Loading tape',12,85,'title','paper');atText(s,'Phase description','The Spectrum is preparing your game.',12,111,'hint','paper');rect(s,'Measured progress track',296,8,'paper',12,148);rect(s,'Measured progress fill',132,4,'red',14,150);atText(s,'Progress explanation','Tape playback in progress.',12,168,'hint','paper');footer(s,'B Cancel',true,'Return to your library');return s;
}],
['recovery','08 / ROM recovery','Library remains available. Explain the missing prerequisite and retain control edits.',p=>{
 const s=screen(p,'Recovery','ROM needed','red');header(s,'Spectrum ROM needed','Recovery');atText(s,'Library availability','Your library is ready.',12,54,'title');atText(s,'Setup instruction','Add the required ROM using desktop\nsetup, then try Play again.',12,81,'body','ink',296);atText(s,'Preserved objects','Games and control edits are kept.',12,131,'hint');menuRow(s,166,'Back to library','',true);footer(s,'A Library    B Back');return s;
}],
['game','09 / Gameplay illustration','Original demo geometry. This is a guest-video ownership illustration, not a screenshot of a licensed title.',p=>{
 const s=screen(p,'Gameplay','Illustrative guest');inst(s,'Game','Original guest illustration',0,0);atText(s,'Illustration qualification','Illustrative game canvas',12,12,'body','paper');atText(s,'Escape instruction','Use escape to open Actions.',12,41,'hint','paper');hotspots.escape=s.id;return s;
}],
['stop','10 / Stop confirmation','Keep playing is focused first. Confirming stop returns to the same library selection.',p=>{
 const s=screen(p,'Stop','Confirm destructive return','red');header(s,'Stop this game?','Recovery');atText(s,'Consequence','Current progress will be lost.',12,61,'title');atText(s,'No implied save','No save state has been created.',12,89,'hint');hotspots.keep=menuRow(s,128,'Keep playing','',true).id;hotspots.confirm=menuRow(s,165,'Stop and open library').id;footer(s,'A Choose    B Keep playing');return s;
}]
];
for(let start=0;start<definitions.length;start+=5){const row=stack(b,'Screen row '+(start/5+1),1736,'HORIZONTAL',32);for(const[key,title,description,build]of definitions.slice(start,start+5)){screens[key]=tile(row,key,title,description,build).id;}}
b.placeholder=false;
return {...ids(),screens,hotspots,board:b.id,bounds:{width:b.width,height:b.height},screenCount:Object.keys(screens).length};

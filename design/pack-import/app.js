const content=document.querySelector('#content'),notice=document.querySelector('#notice');
let phase='choose',plan=null,rows=[],selected=null,filter='all',real=false,stale=false,progress=0;
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const hash=n=>n.toString(16).padStart(64,'0');
function sample(){
 real=false;stale=false;filter='all';
 rows=[{sha:hash(1),title:'Orbit Station',paths:['games/Orbit Station.tap'],state:'new',known:true},
 {sha:hash(2),title:'Paper Pilot',paths:['games/Paper Pilot.z80'],state:'new',known:true},
 {sha:hash(3),title:'Night Relay',paths:['games/Night Relay.tap','alternate/Night Relay.z80'],state:'conflict',known:true},
 {sha:hash(4),title:'untitled-1985',paths:['unidentified/untitled-1985.tap'],state:'new',known:false},
 {sha:hash(5),title:'Copper Canyon',paths:['games/Copper Canyon.tap','copies/Copper Canyon.tap'],state:'existing',known:true}];
 rows.forEach(r=>r.choice=r.state==='conflict'?'unresolved':r.paths[0]);
 plan={source:{kind:'zip'},baseGeneration:7,report:{excluded:[{path:'broken/empty.sna',reason:'Empty media file'}],duplicates:[{path:'copies/Copper Canyon.tap'}]}};
 selected=rows[0].sha;phase='review';notice.textContent='Original illustrative pack: 5 unique releases, 1 excluded file. No commercial games are included.';render(true);
}
function counts(){return {add:rows.filter(r=>r.state!=='existing'&&r.choice&&r.choice!=='unresolved').length,existing:rows.filter(r=>r.state==='existing').length,skip:rows.filter(r=>!r.choice).length,unresolved:rows.filter(r=>r.choice==='unresolved').length,unknown:rows.filter(r=>!r.known&&r.choice&&r.choice!=='unresolved').length};}
function button(action,label,primary=false,disabled=false){return `<button data-action="${action}" ${primary?'class="primary"':''} ${disabled?'disabled':''}>${label}</button>`;}
function render(focus=false){
 document.querySelectorAll('.steps li').forEach((e,i)=>{const active=i===(phase==='choose'||phase==='error'?0:phase==='review'||phase==='stale'?1:2);e.classList.toggle('active',active);if(active)e.setAttribute('aria-current','step');else e.removeAttribute('aria-current');});
 if(phase==='choose') content.innerHTML=`<div class="layout"><section class="panel"><h2 tabindex="-1">01 / Choose your pack</h2><p>Start with the sample to explore duplicates, unknown titles and a format decision.</p><div class="actions">${button('sample','Preview sample pack',true)}</div><div class="upload"><label for="plan-file">Open an importer preview</label><p class="muted">Choose the JSON produced by <code>pack_import.py preview</code>. You can edit its choices here and export it back to the importer.</p><input id="plan-file" type="file" accept=".json,application/json"></div><p class="muted">ZIP and TAR extraction happens in the desktop importer. This browser prototype reads preview JSON only.</p></section><aside class="panel summary"><h2>A little preparation.</h2><ul class="rules"><li>Your current library stays.</li><li>Control presets stay yours.</li><li>Identical releases are deduplicated.</li><li>Unknown titles stay visible.</li></ul><p>Choose a pack you already have. Metadata and covers can be added separately.</p>${button('unsafe','Try unsafe-pack recovery')}</aside></div>`;
 else if(phase==='review'||phase==='stale') review();
 else if(phase==='publishing') content.innerHTML=`<section class="panel"><h2 tabindex="-1">03 / Import demonstration</h2><p>${['Preparing selected releases','Copying and checking media','Verifying the complete library','Committing publication pointer'][progress]}</p><div class="progress" aria-hidden="true">${[0,1,2,3].map(i=>`<span class="${i<=progress?'done':''}"></span>`).join('')}</div><p role="status">Step ${progress+1} of 4 · Simulated operation</p><p class="muted">The real importer checks copied hashes and commits only after verification. The previous library remains available until commit.</p></section>`;
 else if(phase==='complete') complete();
 else if(phase==='error') content.innerHTML=`<section class="panel error"><h2 tabindex="-1">This pack could not be imported.</h2><p>The demonstration archive contains a file that escapes its folder.</p><pre>../outside/escape.tap\nReason: unsafe archive path</pre><p>No part of the pack was published. Your existing library and controls remain available.</p><div class="actions">${button('choose','Choose another pack',true)}${button('sample','Use the safe sample')}</div></section>`;
 if(focus)content.querySelector('h2')?.focus();
}
function review(){
 const c=counts(),r=rows.find(r=>r.sha===selected),excluded=plan.report.excluded||[];
 const visible=rows.filter(x=>filter==='all'||(filter==='decisions'?x.state==='conflict':filter==='unknown'?!x.known:filter==='selected'?Boolean(x.choice)&&x.choice!=='unresolved':true));
 content.innerHTML=`<div class="stats"><div class="stat"><b>${rows.length}</b>Unique releases</div><div class="stat"><b>${c.add}</b>${real?'Selected releases':'New releases selected'}</div><div class="stat"><b>${excluded.length}</b>Excluded files</div></div><div class="layout"><section class="panel"><h2 tabindex="-1">02 / Review your releases</h2><p class="muted">${real?'Imported preview JSON · Exact library deduplication happens in the CLI.':'Sample pack · illustrative-games.zip · Library generation 7'}</p><div class="toolbar"><div><label for="filter">Show releases</label><select id="filter">${[['all','All releases'],['decisions','Format decisions'],['unknown','Unidentified titles'],['selected','Selected for import']].map(([v,l])=>`<option value="${v}" ${v===filter?'selected':''}>${l}</option>`).join('')}</select></div><span>${c.unresolved} decisions left</span></div><div>${visible.length?visible.map(x=>`<article class="release ${x.sha===selected?'selected':''}"><div><h3>${esc(x.title)}</h3><span class="badge ${x.state==='conflict'?'warn':x.state==='existing'?'ok':''}">${x.state==='conflict'?'Format decision':x.state==='existing'?'Already in library':'Release candidate'}</span>${!x.known?'<span class="badge warn">Unidentified</span>':''}<p class="muted">${esc(x.choice==='unresolved'?'Choose a format or skip':x.choice||'Skipped')} ${x.paths.length>1?`· ${x.paths.length} aliases`:''}</p></div><button data-inspect="${x.sha}" aria-label="Review ${esc(x.title)}" ${x.sha===selected?'aria-current="true"':''}>Review</button></article>`).join(''):'<p class="empty">No releases match this filter. Choose All releases to return.</p>'}</div>${excluded.length?`<details><summary>${excluded.length} excluded file${excluded.length===1?'':'s'}</summary>${excluded.map(x=>`<p class="note">${esc(x.path)}<br>${esc(x.reason)}</p>`).join('')}</details>`:''}<div class="actions">${button('choose','Back to choose')}${button('stale','Try changed-library recovery')}</div></section><aside class="panel summary"><h2>Import summary</h2><dl><div><dt>${real?'Selected':'New releases'}</dt><dd>${c.add}</dd></div><div><dt>Already in library</dt><dd>${real?'Checked by CLI':c.existing}</dd></div><div><dt>Skipped</dt><dd>${c.skip}</dd></div><div><dt>Unidentified selected</dt><dd>${c.unknown}</dd></div><div><dt>Control presets</dt><dd>Preserved</dd></div></dl>${stale?'<p class="note"><strong>Review is out of date.</strong><br>The library changed. The real importer requires a fresh preview before publication. Your choices remain visible.</p>':c.unresolved?'<p class="note">Resolve each format decision or explicitly skip it before continuing.</p>':!c.add?'<p class="note">No new releases selected. There is nothing to publish.</p>':'<p class="note">Existing games stay in your library. Importing does not qualify a release for automatic launch.</p>'}<div class="actions">${button('publish','Simulate import',true,stale||Boolean(c.unresolved)||!c.add)}${real?button('export','Export reviewed plan',false,stale||Boolean(c.unresolved)):''}${stale?button('refresh',real?'Return to preview setup':'Refresh sample preview',true):''}</div>${r?`<section class="detail" aria-label="Selected release"><h3 tabindex="-1">${esc(r.title)}</h3>${r.state==='conflict'?'<p>The same bytes appear under different extensions. Check the pack and choose the actual format.</p>':''}${r.state==='existing'?'<p>The existing release and its settings will be retained.</p>':`<div class="choice"><label for="choice">Release choice</label><select id="choice"><option value="unresolved" ${r.choice==='unresolved'?'selected':''}>Choose a file…</option>${r.paths.map(p=>`<option value="${esc(p)}" ${r.choice===p?'selected':''}>${esc(p)}</option>`).join('')}<option value="" ${r.choice===null?'selected':''}>Skip this release</option></select></div>`}${!r.known?'<p class="note">Filename used as title. Machine model is an assumption, not tested compatibility. Identify it with an explicit metadata sidecar.</p>':''}<p class="hash">Release SHA-256<br>${esc(r.sha)}</p></section>`:''}</aside></div>`;
}
function complete(){
 const c=counts();content.innerHTML=`<section class="panel success"><p class="eyebrow">Demonstration complete</p><h2 tabindex="-1">Your library has room for more.</h2><div class="stats"><div class="stat"><b>${c.add}</b>${real?'Selections demonstrated':'New releases added'}</div><div class="stat"><b>${real?'—':c.existing}</b>Duplicates retained</div><div class="stat"><b>${c.unknown}</b>Titles to identify</div></div><p>No actual files were published. A real import creates a verified generation and keeps the previous one for recovery.</p>${c.unknown?'<p class="note">Unidentified titles keep their filenames. Add exact-hash metadata when you have a reliable identification.</p>':''}<p>Your existing control presets remain yours.</p><div class="actions"><a href="../proposal.html">Open Pocket library walkthrough →</a>${button('report','Download demo report')}${button('review','Back to review')}${button('choose','Import another pack')}</div></section>`;
}
function download(value,name){const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+'\n'],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
content.addEventListener('click',e=>{
 const inspect=e.target.closest('[data-inspect]');if(inspect){selected=inspect.dataset.inspect;render();(content.querySelector('#choice')||content.querySelector('.detail h3'))?.focus();return;}
 const action=e.target.closest('[data-action]')?.dataset.action;if(!action)return;
 if(action==='sample'||action==='refresh'&&!real){sample();return;}
 if(action==='choose'||action==='refresh'){phase='choose';notice.textContent='';render(true);}
 if(action==='unsafe'){phase='error';notice.textContent='Recovery scenario · illustrative unsafe archive';render(true);}
 if(action==='stale'){stale=true;phase='stale';notice.textContent='Demonstration: the destination library changed after preview.';render(true);}
 if(action==='review'){phase='review';render(true);}
 if(action==='export'){const result=structuredClone(plan);rows.forEach(r=>result.choices[r.sha]=r.choice);download(result,'spectrumdeck-reviewed-plan.json');notice.textContent='Reviewed choices exported. Use the same source, library and options in the CLI; it verifies the fingerprint before publishing.';}
 if(action==='report')download({prototype:true,publication:'simulated',source:plan.source,summary:counts(),choices:rows.map(r=>({sha256:r.sha,path:r.choice})),excluded:plan.report.excluded||[]},'spectrumdeck-demo-report.json');
 if(action==='publish'){
  if(stale||counts().unresolved||!counts().add)return;
  phase='publishing';progress=0;notice.textContent='Publication simulation · no SD writes';render(true);
  const timer=setInterval(()=>{progress++;if(progress===4){clearInterval(timer);phase='complete';notice.textContent='Import demonstration finished.';render(true);}else render();},450);
 }
});
content.addEventListener('change',async e=>{
 if(e.target.id==='filter'){filter=e.target.value;render();content.querySelector('#filter').focus();}
 if(e.target.id==='choice'){const r=rows.find(x=>x.sha===selected);r.choice=e.target.value||null;render();content.querySelector('#choice')?.focus();}
 if(e.target.id==='plan-file'){
  const file=e.target.files[0];if(!file)return;
  try{
   if(file.size>16*1024*1024)throw Error('Preview JSON exceeds the 16 MiB prototype limit.');
   const data=JSON.parse(await file.text());
   if(data.version!==1||!/^[a-f0-9]{64}$/.test(data.fingerprint)||!data.report||!Array.isArray(data.report.included)||!data.candidates||!data.choices)throw Error('Choose a version-1 JSON preview produced by pack_import.py.');
   const entries=Object.entries(data.candidates);if(entries.length>100000)throw Error('Too many releases.');
   if(entries.some(([sha,paths])=>! /^[a-f0-9]{64}$/.test(sha)||!Array.isArray(paths)||!paths.length||paths.some(p=>typeof p!=='string')||!(sha in data.choices)||(data.choices[sha]!==null&&!paths.includes(data.choices[sha]))))throw Error('The preview contains invalid candidates or choices.');
   const unknown=new Set((data.report.unknown||[]).map(x=>x.sha256));
   const prepared=entries.map(([sha,paths])=>({sha,paths,title:paths[0].split('/').pop().replace(/\.[^.]+$/,''),known:!unknown.has(sha),state:new Set(paths.map(p=>p.split('.').pop().toLowerCase())).size>1?'conflict':'new',choice:data.choices[sha]}));
   prepared.forEach(r=>{if(r.state==='conflict'&&r.choice===null)r.choice='unresolved';});
   plan=data;rows=prepared;real=true;stale=false;filter='all';selected=rows[0]?.sha;phase='review';notice.textContent='Real preview data loaded. Publication remains simulated; export your choices to use the actual importer.';render(true);
  }catch(error){notice.textContent='Preview could not be opened. '+error.message;}
 }
});
render();

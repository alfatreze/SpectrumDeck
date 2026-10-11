(async()=>{
const roles={"heading": {"id": "S:449d1cd14b99b1c7a1d014a455ed6da8c615c02a,", "fontName": {"family": "SpectrumDeck Tamzen 10x20", "style": "Bold"}, "size": 20, "line": 24}, "title": {"id": "S:784985d486d4b269af8bdc2da9218ecaf8efe380,", "fontName": {"family": "SpectrumDeck Tamzen 7x14", "style": "Bold"}, "size": 14, "line": 18}, "body": {"id": "S:ff54fd465afb7904ad97d96fce7816a4d6e7fe94,", "fontName": {"family": "SpectrumDeck Tamzen 6x12", "style": "Regular"}, "size": 12, "line": 16}, "body-bold": {"id": "S:9c7146d195b7fe603180b41c267188ef586a6e51,", "fontName": {"family": "SpectrumDeck Tamzen 6x12", "style": "Bold"}, "size": 12, "line": 16}, "hint": {"id": "S:57c9615b1fffe740049a72a5da789d559fb35336,", "fontName": {"family": "SpectrumDeck Tamzen 6x12", "style": "Regular"}, "size": 12, "line": 14}, "micro": {"id": "S:6773784f09666d8bf3c75a7cb0b6bf33bbb3698d,", "fontName": {"family": "SpectrumDeck Tamzen 5x9", "style": "Regular"}, "size": 9, "line": 12}, "native": {"id": "S:8429204aa119fb8930913f5bdadb24eaf054dfd3,", "fontName": {"family": "SpectrumDeck Tamzen 6x12", "style": "Regular"}, "size": 12, "line": 14}, "body-large": {"id": "S:6e7e157cec90e2979ece0d23854be6b4fe78f1ff,", "fontName": {"family": "SpectrumDeck Tamzen 7x14", "style": "Regular"}, "size": 14, "line": 18}, "doc-title": {"id": "S:ca4345c9112896009d9f8e3e7df643257c8effe9,", "fontName": {"family": "SpectrumDeck Tamzen 10x20", "style": "Bold"}, "size": 40, "line": 44}, "doc-body": {"id": "S:714afcd792bf8ee0ef875f219fdda50294a4d31c,", "fontName": {"family": "SpectrumDeck Tamzen 7x14", "style": "Regular"}, "size": 14, "line": 21}};
const wordmark={family:'Departure Mono',style:'Regular'};
const required=[...Object.values(roles).map(r=>r.fontName),wordmark];
const available=await figma.listAvailableFontsAsync();
const missing=required.filter(f=>!available.some(a=>a.fontName.family===f.family&&a.fontName.style===f.style));
if(missing.length)return {status:'pending-fonts',missingFonts:[...new Map(missing.map(f=>[f.family+'/'+f.style,f])).values()],mutatedNodeIds:[],mutatedStyleIds:[]};
const styles=[];
for(const [role,r] of Object.entries(roles)){const s=await figma.getStyleByIdAsync(r.id);if(!s||s.type!=='TEXT')throw Error('Missing text style: '+role);styles.push([role,r,s]);}
const header=await figma.getNodeByIdAsync('9:38');if(!header||header.type!=='TEXT')throw Error('Library wordmark master is missing');
for(const f of required)await figma.loadFontAsync(f);
const changed=[];
for(const [role,r,s] of styles){s.fontName=r.fontName;s.fontSize=r.size;s.lineHeight={unit:'PIXELS',value:r.line};s.letterSpacing={unit:'PIXELS',value:0};s.description='Accepted SpectrumDeck typography: native pixel grid; '+role;changed.push(s.id);}
let brand=(await figma.getLocalTextStylesAsync()).find(s=>s.name==='SpectrumDeck/wordmark');if(!brand)brand=figma.createTextStyle();
brand.name='SpectrumDeck/wordmark';brand.fontName=wordmark;brand.fontSize=22;brand.lineHeight={unit:'PIXELS',value:28};brand.letterSpacing={unit:'PIXELS',value:0};brand.description='SpectrumDeck identity only. Departure Mono native 11 px grid at exact 2×.';
await header.setTextStyleIdAsync(brand.id);changed.push(brand.id);
return {status:'applied',mutatedNodeIds:[header.id],mutatedStyleIds:changed,wordmarkStyleId:brand.id};

})().then(result=>{console.log(result);figma.closePlugin(result.status==='applied'?'SpectrumDeck fonts applied.':'Install SpectrumDeck editable fonts, restart Figma and retry.');}).catch(e=>figma.closePlugin(e.message));

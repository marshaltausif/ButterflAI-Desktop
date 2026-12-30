{
const preview=document.documentElement.dataset.edition==='online'
const select=$('provider'), settings=new Map()
for(const [key,label] of Object.entries({groq:'Groq API',router:'OpenRouter',lmstudio:'LM Studio'}))select.add(new Option(label,key))
select.options[0].textContent='Ollama · Local'
select.options[1].textContent='ChatGPT via Codex'
select.options[2].textContent='OpenAI API'
if(preview){
 for(const opt of [...select.options])if(['local','lmstudio'].includes(opt.value))opt.remove()
 select.value='chatgpt'
 select.dispatchEvent(new Event('change'))
 document.title='ButterflAI · Online preview'
}
const menu=document.createElement('button')
menu.textContent='Connections';menu.id='connections'
$('systemState').after(menu)
$('providerCheck').textContent='Settings'
$('providerCheck').onclick=()=>menu.click()
let reference=''
const setup=()=>settings.get(select.value)||{}
function state(){
 const p=select.value,c=setup()
 if(p!=='blueprint')$('providerNote').textContent=({local:'Ollama · '+(c.model||'qwen3:4b')+' · on this PC',chatgpt:'ChatGPT via Codex · uses your plan',lmstudio:'Local server · port 1234',api:'OpenAI · separate API billing',router:'Online · OpenRouter',groq:'Online · Groq'}[p])+(c.model&&p!=='local'?' · '+c.model:'')+(reference?' · reference attached':'')
}
const connectionNote=document.createElement('small')
connectionNote.id='connectionNote'
connectionNote.style.cssText='display:block;font-size:13px;font-weight:600;margin:4px 0'
$('providerNote').after(connectionNote)
let version=0
async function reportConnection(){
 const id=++version,p=select.value
 connectionNote.textContent=''
 if(!onlineProvider(p))return
 if(p!=='chatgpt'&&setup().apiKey){connectionNote.textContent='Key entered for this session · not validated';return}
 if(p==='groq'||p==='router'){connectionNote.textContent='No key entered · open Connections';return}
 connectionNote.textContent='Checking connection…'
 try{
  const info=await api('providers')
  if(id!==version)return
  connectionNote.textContent=p==='chatgpt'?(info.codexMessage||'Check Codex in Connections'):(info.api?'API key detected · not validated':'No API key detected · open Connections')
 }catch(e){if(id===version)connectionNote.textContent='Could not check connection · open Settings'}
}
function onlineProvider(p){return ['chatgpt','api','groq','router'].includes(p)}
select.addEventListener('change',()=>{state();reportConnection()});state();reportConnection()
menu.onclick=()=>{
 modal('AI connections',`<div id="connectionsBox"><label>Design engine<select id="engineChoice"></select></label><p id="providerHelp"></p><label id="modelLine">Model ID<input id="modelChoice" list="installedModels" maxlength="150" autocomplete="off"><datalist id="installedModels"></datalist></label><label id="secretLine">API key · held in this page until reload<input id="credential" type="password" autocomplete="off" maxlength="512"></label><p id="connStatus" role="status"></p><label><input type="checkbox" id="fixOnce"> Allow up to two extra model requests for repairs. Hosted usage may be billed.</label><div class="row"><button id="diagnose">Check setup</button><button id="useConnection" class="primary">Use connection</button></div></div>`)
 const e=$('engineChoice')
 for(const x of select.options)if(x.value!=='blueprint')e.add(new Option(x.text,x.value))
 e.value=select.value==='blueprint'?(preview?'chatgpt':'local'):select.value
 e.onchange=()=>{
  const p=e.value,c=settings.get(p)||{}
  $('providerHelp').textContent=({local:'Check setup starts local Ollama and lists installed models. No download.',chatgpt:'Uses your Codex CLI login. No API key needed.',api:'Uses OpenAI Responses. Leave the key blank to use the server environment.',router:'Sends your brief to OpenRouter and its selected model. Enter provider/model.',groq:'Uses Groq chat completions. Choose a JSON-capable model.',lmstudio:'Start the LM Studio server at 127.0.0.1:1234 and enter the loaded model ID.'})[p]
  $('modelChoice').value=c.model||(p==='local'?'qwen3:4b':'')
  $('modelLine').hidden=p==='chatgpt';$('secretLine').hidden=!['groq','router','api'].includes(p)
  $('credential').value=c.apiKey||'';$('fixOnce').checked=c.repair??(p==='local')
  $('installedModels').replaceChildren();$('connStatus').textContent=''
 }
 e.onchange()
 $('diagnose').onclick=async()=>{
  const p=e.value,txt=$('connStatus');txt.textContent='Checking…'
  try{
   if(p==='local'){
    const {models}=await api('localModels')
    if(e.value!==p)return
    $('installedModels').replaceChildren(...models.map(m=>new Option(m,m)))
    if(!models.includes($('modelChoice').value))$('modelChoice').value=models[0]||''
    txt.textContent=models.length?'Available · '+models.join(', '):'No models installed. Pull a model with Ollama first.'
   }else if(p==='chatgpt'){
    txt.textContent='Checking Codex…'
    const info=await api('providers')
    if(e.value===p)txt.textContent=info.codexMessage
   }
   else txt.textContent=(!($('modelChoice').value.trim())&&p!=='api')?'Enter a model ID.':p!=='lmstudio'&&!$('credential').value&&!(p==='api'&&(await api('providers')).api)?'API key missing.':'Configuration present. Choose Design to test inference.'
  }catch(err){txt.textContent=err.message}
 }
 const resetEngine=e.onchange
 e.onchange=()=>{resetEngine();if(onlineProvider(e.value))$('diagnose').click()}
 if(onlineProvider(e.value))$('diagnose').click()
 $('credential').oninput=()=>{$('connStatus').textContent=$('credential').value.trim()?'Key entered · not validated':'Key field empty · Check setup for a configured key'}
 $('useConnection').onclick=()=>{
  settings.set(e.value,{model:$('modelChoice').value.trim(),apiKey:$('credential').value.trim(),repair:$('fixOnce').checked})
  select.value=e.value;select.dispatchEvent(new Event('change'));$('modal').close()
 }
 $('modal').addEventListener('close',()=>{if($('credential'))$('credential').value=''},{once:true})
}
const tools=document.createElement('div');tools.id='briefTools'
tools.innerHTML='<button id="addPaper">+ Reference</button><button id="sampleBrief">Try a brief</button>'
$('guided').append(tools)
let k=0
$('sampleBrief').onclick=()=>{
 if(briefInput.value.trim()&&!confirm('Replace the current brief?'))return
 if(select.value==='blueprint'){select.value=preview?'chatgpt':'local';select.dispatchEvent(new Event('change'))}
 briefInput.value=['915 MHz dipole along Z with a 4 mm gap','Square wire loop in XY at 1.25 GHz','Design a 5.8 GHz monopole over a square ground plane','2.45 GHz bowtie antenna with a 2 mm gap'][k++%4];briefInput.dispatchEvent(new Event('input'));briefInput.focus()
}
$('addPaper').onclick=()=>{
 modal('Design reference','<p>Search sends only keywords to Europe PMC. Attach selected dimensions or paste your own notes. Attached text goes to your chosen model with the next brief.</p><div class="row"><input id="termsV1" placeholder="Vivaldi antenna"><button id="searchV1">Search papers</button></div><div id="refsV1"></div><textarea id="refNote" rows="5" maxlength="1600" placeholder="Reference dimensions in mm"></textarea><button class="primary" id="attachV1">Save reference</button>')
 $('refNote').value=reference
 $('searchV1').onclick=async()=>{
  const host=$('refsV1');host.textContent='Searching…'
  try{
   const rows=await api('literature',{query:$('termsV1').value})
   host.textContent=rows.length?'Select a paper to read its dimensions.':'No open-access matches. Try fewer keywords.'
   for(const row of rows){
    let b=document.createElement('button');b.textContent=row.title;host.append(b)
    b.onclick=async()=>{try{const r=await api('literature',{id:row.id});host.textContent='Choose a passage, then edit the reference below.'
    for(const t of r){const b=document.createElement('button');b.textContent=t;host.append(b);b.onclick=()=>$('refNote').value=(row.id+' '+t).slice(0,1600)}}catch(err){host.textContent=err.message}}
   }
  }catch(err){host.textContent=err.message}
 }
 $('attachV1').onclick=()=>{reference=$('refNote').value.trim();$('addPaper').textContent=reference?'Edit reference':'+ Reference';state();$('modal').close()}
}
window.prepareDraft=()=>{
 const cfg={repair:select.value==='local',...setup(),reference}
 if(!cfg.model)delete cfg.model
 return cfg
}

// The online path starts with a source choice. Opening a paper never sends it to a model.
const onlineModel=()=>['chatgpt','api','groq','router'].includes(select.value)
const originalDesign=designer.onclick
const paperTerms=text=>{
 const skip=new Set('a an the and at or for make design create draw simulate build please with of on to from feed fed free space using mm ghz mhz in db me i want my should have be by is it ohm ohms returns loss low high bandwidth gain must than below above dimensions'.split(' '))
 return [...new Set((text.toLowerCase().match(/[a-z][a-z0-9]{1,}/g)||[]).filter(x=>!skip.has(x)))].slice(0,5).join(' ')
}
function sourceReview(data){
 const paper=data.project.designSpec?.paper
 if(!paper)return
 const block=document.createElement('details'),head=document.createElement('summary')
 head.textContent='Published dimensions · '+paper.evidence.length+' source checks'
 block.append(head);block.open=true
 const p=document.createElement('p')
 p.textContent=paper.status+' Only text, tables and captions were read. Keep the baseline and save changes as a separate project.'
 block.append(p)
 const table=document.createElement('table')
 table.style.cssText='width:100%;font-size:13px;overflow-wrap:anywhere;table-layout:fixed'
 for(const row of [['Variable','Published value','Source'],...paper.evidence.map(e=>[e.variable,e.printed+' '+e.unit,paper.locators[e.section]])]){
  const tr=table.insertRow()
  for(const item of row)tr.insertCell().textContent=item
 }
 block.append(table)
 const a=document.createElement('a')
 a.href='https://pmc.ncbi.nlm.nih.gov/articles/'+encodeURIComponent(paper.id)+'/';a.removeAttribute('href');a.textContent='Original source · '+paper.id
 block.append(a)
 $('body').prepend(block)
}
function paperPicker(){
 const prompt=briefInput.value.trim(),provider=select.value,freq=val('designGHz'),rev=revision
 modal('Choose a research paper','<p>Search sends the keywords below to Europe PMC. Select a paper and review its dimensions before sending excerpts to your chosen model.</p><div class="row"><input id="sourceTerms" aria-label="Search keywords" maxlength="160"><button id="findSource" class="primary">Search papers</button></div><p role="status" id="srcStatus"></p><div id="sourceList" style="max-height:32vh;overflow:auto"></div><div id="articleView"></div><p>For a new design without a published baseline, use your own brief.</p><button id="fromBrief" class="wide">Design from brief only</button>')
 const status=$('srcStatus'),rows=$('sourceList'),view=$('articleView'),terms=$('sourceTerms')
 const marker=document.createElement('div')
 marker.className='paperPointer';marker.textContent='➤';marker.hidden=true;marker.setAttribute('aria-hidden','true')
 $('body').append(marker)
 let focus,hide
 function pointAt(el){
  if(!el||!el.isConnected||matchMedia('(prefers-reduced-motion: reduce)').matches)return
  focus?.classList.remove('paperFocus');focus=el;el.classList.add('paperFocus')
  marker.hidden=false
  const root=marker.offsetParent
  if(!root)return
  const box=root.getBoundingClientRect(),r=el.getBoundingClientRect()
  marker.style.left=(r.left-box.left+root.scrollLeft+14)+'px'
  marker.style.top=(r.top-box.top+root.scrollTop+Math.min(r.height*.6,32))+'px'
  clearTimeout(hide);hide=setTimeout(()=>{marker.hidden=true;focus?.classList.remove('paperFocus')},1300)
 }
 terms.value=paperTerms(prompt)
 if(preview){
  $('fromBrief').textContent='Return to brief'
  $('fromBrief').previousElementSibling.textContent='Use the source excerpts to inform your design. Exact reconstruction is only available as a research experiment.'
 }
 let seq=0
 const live=n=>n===seq&&status.isConnected&&$('modal').open
 const same=()=>prompt===briefInput.value.trim()&&provider===select.value&&rev===revision&&freq===val('designGHz')
 $('fromBrief').onclick=()=>{if(!same())return status.textContent='Workspace changed. Reopen Design.';$('modal').close();if(!preview)submitAgent(true)}
 const read=async row=>{
  const n=++seq;view.replaceChildren();status.textContent='Reading tables and captions…';pointAt(status)
  try{
   const src=await api('literature',{id:row.id,detailed:true})
   if(!live(n))return
   rows.hidden=true;status.textContent=src.title
   const back=document.createElement('button');back.textContent='← Results'
   back.onclick=()=>{++seq;rows.hidden=false;view.replaceChildren();status.textContent='Select a source.'}
   const link=document.createElement('a');link.href='https://pmc.ncbi.nlm.nih.gov/articles/'+src.id+'/';link.target='_blank';link.rel='noreferrer';link.textContent=' Open '+src.id
   const passages=document.createElement('div');passages.style.cssText='max-height:29vh;overflow:auto;margin:10px 0;line-height:1.5'
   for(const entry of src.sections){
    const item=document.createElement('details'),h=document.createElement('summary'),p=document.createElement('p')
    h.textContent=entry.label;p.textContent=entry.text;p.style.whiteSpace='pre-wrap'
    item.append(h,p);passages.append(item)
   }
   const note=document.createElement('p');note.textContent='The baseline uses published dimensions and frequency. Images are excluded. Missing details will be reported before simulation.'
   const make=document.createElement('button');make.className='primary wide';make.textContent='Send excerpts to '+select.selectedOptions[0].textContent+' and draw baseline'
   const progress=document.createElement('p');progress.setAttribute('role','status')
   view.append(back,passages,note,make,progress)
   const info=document.createElement('p');info.textContent=[src.id,src.doi].filter(Boolean).join(' · ')
   view.prepend(info)
   if(preview||!onlineModel()){
    make.hidden=true;note.textContent='Select one excerpt to include in your next request. You can edit it before sending. Values in figures still need manual review.'
    const notes=document.createElement('textarea');notes.maxLength=1600;notes.rows=4;notes.placeholder='Review source notes and units'
    const attach=document.createElement('button');attach.textContent='Attach to brief';attach.className='primary wide'
    for(const [index,item] of [...passages.children].entries()){
     const use=document.createElement('button');use.textContent='Use excerpt'
     use.onclick=()=>{const e=src.sections[index];notes.value=(src.id+' '+e.label+' '+e.text).slice(0,1600)}
     item.append(use)
    }
    attach.onclick=()=>{reference=notes.value.trim();state();$('modal').close();briefInput.focus()}
    view.append(notes,attach)
   }
   pointAt(passages.firstElementChild||info)
   make.onclick=async()=>{
    if(!same()||running||tuning||study?.active||portBatch)return progress.textContent='Project busy or changed. Reopen Design.'
    if(editing)return progress.textContent='Choose Start new design before reconstructing a paper.'
    if(!prompt||!freq)return progress.textContent='Enter a brief and a frequency in the design panel first.'
    const controls=[make,back,$('fromBrief'),$('findSource')]
    controls.forEach(b=>b.disabled=true);progress.textContent='Checking evidence and building editable CAD…'
    try{
     const data=await api('designer',{prompt,provider,freq,...window.prepareDraft(),reference:'',paper:{id:src.id,digest:src.digest}})
     if(!live(n)||!same()){answer.textContent='Paper draft saved. Use Last draft to review.';return}
     changesReview(data,rev)
    }catch(e){if(live(n))progress.textContent=e.message}
    finally{controls.forEach(b=>b.disabled=false)}
   }
  }catch(e){if(live(n))status.textContent=e.message}
 }
 $('findSource').onclick=async()=>{
  const n=++seq;rows.hidden=false;rows.replaceChildren();view.replaceChildren();status.textContent='Searching open-access articles…'
  try{
   pointAt($('findSource'));const hits=await api('literature',{query:terms.value})
   if(!live(n))return
   status.textContent=hits.length?hits.length+' papers · '+hits[0].terms+' · choose one to inspect':'No matches. Try fewer terms.'
   for(const row of hits){
    const b=document.createElement('button');b.className='wide'
    b.style.cssText='display:block;height:auto;text-align:left;white-space:normal;line-height:1.45;margin:5px 0;padding:10px'
    b.textContent=[row.year,row.journal,row.title].filter(Boolean).join(' · ');b.onclick=()=>{pointAt(b);read(row)};rows.append(b)
   }
   pointAt(rows.firstElementChild)
  }catch(e){if(live(n))status.textContent=e.message}
 }
 terms.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();if(!$('findSource').disabled)$('findSource').click()}}
 terms.focus()
}
designer.onclick=()=>onlineModel()&&briefInput.value.trim()&&!running&&!tuning?paperPicker():originalDesign()
const attachNotes=$('addPaper').onclick
$('addPaper').onclick=()=>onlineModel()?paperPicker():attachNotes()
$('research').textContent='Research papers'
$('research').onclick=()=>paperPicker()
const syncResearch=()=>{$('addPaper').textContent=onlineModel()?(preview?'Find papers':'Paper · experimental'):reference?'Edit reference':'+ Reference'}
select.addEventListener('change',syncResearch);syncResearch()


// Live edits use the exact open revision. A pending proposal cannot replace a newer project.
const agentPanel=document.createElement('div')
agentPanel.id='liveAgent'
agentPanel.style.cssText='display:grid;gap:7px;margin:10px 0;font-size:13px'
agentPanel.innerHTML='<div class="row"><button id="agentEdit">Edit current design</button><button id="agentHistory">History</button></div><div id="agentInfo" style="white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.45"></div><button id="agentTune">Tune dimensions</button>'
briefInput.before(agentPanel)
let activeJob='',editing=false,editBusy=false,oldBrief='',editBrief=''
const blocked=()=>running||study?.active||portBatch||tuning
const displayAgent=()=>{
 const m=project.construction
 $('agentInfo').textContent=editing?(m?m.name+' · '+m.operations.length+' operations\n'+m.variables.map(v=>v.id+' = '+v.value+' '+v.unit).join(' · '):'Select an editable model in Operations first.'):''
 $('agentEdit').textContent=editing?'Start new design':'Edit current design'
 $('agentTune').hidden=preview||!m?.variables.some(x=>x.low<x.high)
 if(editing){
  designer.textContent='Preview edit'
  briefInput.placeholder='Describe a change or set a named dimension, e.g. set span1 to 30 mm'
  $('designOptions').hidden=true
 }
}
function switchMode(value){
 if(editing!==value){
  if(editing)editBrief=briefInput.value
  else oldBrief=briefInput.value
  editing=value;briefInput.value=value?editBrief:oldBrief
 }
 if(!editing){designer.textContent='Design';briefInput.placeholder='Describe the geometry and feed…';$('designOptions').hidden=false}
 displayAgent()
}
$('agentEdit').onclick=()=>{if(editBusy)return;switchMode(!editing);briefInput.focus()}
$('agentTune').textContent='Tune dimensions · experimental'
$('agentTune').onclick=()=>{if(!blocked())window.cadTune()}
$('agentHistory').onclick=()=>{
 modal('Design conversation','<p>Accepted requests travel with this project. Use Undo and Redo to revisit changes in this session.</p><div id="turns"></div>')
 for(const item of project.agentHistory||[]){
  const article=document.createElement('p');article.style.whiteSpace='pre-wrap'
  article.textContent=item.provider+' · '+item.prompt+'\n'+item.changes.map(c=>c.action+' '+c.target+' '+c.values.join(' ')).join('\n')
  $('turns').append(article)
 }
 if(!$('turns').childNodes.length)$('turns').textContent='No accepted requests yet.'
}
const editedHook=window.studioEdited
window.studioEdited=(...args)=>{editedHook?.(...args);displayAgent()}
select.addEventListener('change',()=>{
 agentPanel.hidden=select.value==='blueprint'
 if(agentPanel.hidden){editing=false;return}
 displayAgent()
})
async function reviewTests(spec,provider,freq,band,repair,limited){
 const hosted=onlineModel()
 modal('Confirm design requirements','<p id="reqBrief"></p><p id="reqBand"></p><h3>Automatic checks before meshing</h3><div id="reqChecks"></div><p>Only the listed measurements are extracted from your brief. Check other requirements in the drawing. Return to the brief if a constraint is missing.</p><p id="reqScope"></p><div class="row"><button id="reviseBrief">Edit brief</button><button class="primary" id="approveTests">Confirm and generate</button></div>')
 $('reqBrief').textContent=spec.brief
 $('reqBand').textContent=(band?band.join(' – '):freq)+' GHz · '+select.selectedOptions[0].textContent
 for(const t of [...spec.tests,{key:'Geometry and terminal contacts',value:true}]){
  const row=document.createElement('p');row.style.cssText='padding:6px 10px;margin:3px 0;background:#20314b;border-radius:5px;color:#dceaff'
  row.textContent=t.key+'  '+(t.value===true?'required':JSON.stringify(t.value));$('reqChecks').append(row)
 }
 const stop=spec.tests.some(r=>['unsupported modal port','balanced stack'].includes(r.key))
 if(limited){
  $('reqBand').textContent=limited.join('–')+' GHz cannot be checked in a single sweep. Generate the geometry at '+freq+' GHz and keep your original design brief? Checking the entire range requires separate simulations.'
  $('reqBand').style.cssText='background:#fff0ca;color:#542c06;padding:12px;border-radius:8px'
  if(!stop)$('approveTests').textContent='Generate at '+freq+' GHz only'
 }
 $('approveTests').disabled=stop
 $('reqScope').textContent=stop?'This launch is outside the verified automatic workflow. No model call will be made.':(hosted?'The brief and attached notes will be sent to your selected provider. ':'Local inference only. ')+(repair?'Up to three attempts.':'One attempt.')
 return await new Promise(resolve=>{
   const box=$('modal')
   let accepted=false
   box.addEventListener('close',()=>resolve(accepted),{once:true})
   $('reviseBrief').onclick=()=>{box.close();briefInput.focus()}
   $('approveTests').onclick=()=>{accepted=true;box.close()}
 })
}
function openGeneratedCAD(button,getProject){
 const label=button.textContent
 const info=document.createElement('p')
 info.setAttribute('role','status')
 info.style.cssText='line-height:1.5;margin:6px 0'
 info.textContent='Opens an editable copy in the integrated CAD workspace.'
 button.after(info)
 button.onclick=async()=>{
  const project=getProject()
  button.disabled=true;button.textContent='Opening CAD…'
  info.textContent='Creating the feature tree, linked dimensions and feed markers…'
  const owner=$('modal')
  try{
   const result=await api('native',{mode:'generated',project})
   if(button.isConnected&&owner.open)owner.close()
   answer.textContent='Opened '+result.parts+' CAD features in a separate document. Save as FCStd to keep edits.'
  }catch(err){
   info.textContent='Could not open CAD. '+err.message
   button.disabled=false;button.textContent=label
  }
 }
}
function solidReview(data){
 modal('CAD review · simulation blocked','<div id="cadOrbit" style="width:100%;background:#0b182e;border-radius:9px;overflow:hidden"></div><button class="primary wide" id="openGenerated" style="margin-top:10px">Open in CAD</button><p id="solidStatus" role="status"></p><p id="solidDetails"></p><div class="row"><button id="cadSaveStep">Export STEP</button><button id="cadSaveOps">Save operations</button><button id="cadRebuild" class="primary">Rebuild CAD</button></div><details><summary>Edit dimensions and operations</summary><textarea id="solidRecipe" spellcheck="false" style="width:100%;height:270px;font-family:monospace"></textarea></details><p id="solidNotes"></p>')
 const view=$('cadOrbit'),status=$('solidStatus'),source=$('solidRecipe'),button=$('cadRebuild')
 const scene=new T.Scene(),cam=new T.PerspectiveCamera(35,1,.01,10000)
 cam.up.set(0,0,1)
 const rend=new T.WebGLRenderer({antialias:true,alpha:true}),controls=new OrbitControls(cam,rend.domElement)
 rend.setPixelRatio(Math.min(devicePixelRatio,2))
 view.append(rend.domElement)
 scene.add(new T.HemisphereLight(0xffffff,0x7a93ac,1.7))
 const light=new T.DirectionalLight(0xfff5dc,2.1)
 light.position.set(1,-1,2);scene.add(light)
 const material=new T.MeshStandardMaterial({color:0xb4d1eb,side:T.DoubleSide,roughness:.52,metalness:.17})
 const mesh=new T.Mesh(new T.BufferGeometry(),material);scene.add(mesh)
 const render=()=>rend.render(scene,cam)
 controls.addEventListener('change',render)
 let current,closed=false
 openGeneratedCAD($('openGenerated'),()=>({name:current.model.name,construction:current.model,freq:data.frequencyGHz,z0:data.referenceOhm||50}))
 const resize=()=>{const w=view.clientWidth||440,h=Math.min(340,Math.round(w*.73));rend.setSize(w,h);cam.aspect=w/h;cam.updateProjectionMatrix();render()}
 window.addEventListener('resize',resize)
 const show=r=>{
  current=r
  mesh.geometry.dispose()
  const g=mesh.geometry=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(r.triangles,3));g.computeVertexNormals();g.computeBoundingSphere()
  const {center,radius}=g.boundingSphere
  controls.target.copy(center)
  cam.position.copy(center).addScaledVector(new T.Vector3(.46,-.52,1).normalize(),radius*3.7)
  cam.near=radius/10000;cam.far=radius*40;cam.lookAt(center);controls.update();resize()
  status.textContent='CAD only · '+r.solids+(r.solids===1?' solid':' solids')+' · '+r.ports.length+' port gaps checked. '+(r.blocked||'Solver conversion has not been verified for this revision.')+' No mesh or RF result.'
  $('solidDetails').textContent=[...r.ports.map(p=>p.name+' · '+Number(p.gap.toPrecision(6))+' mm'),...r.trace.filter(t=>t.errorBoundMM!=null).map(t=>t.id+' · exponential edge · interpolation error ≤ '+t.errorBoundMM.toPrecision(4)+' mm')].join(' / ')
  source.value=JSON.stringify(r.model,null,2)
  $('solidNotes').textContent=r.model.assumptions
  $('openGenerated').disabled=$('cadSaveOps').disabled=$('cadSaveStep').disabled=false
 }
 source.oninput=()=>{$('openGenerated').disabled=$('cadSaveOps').disabled=$('cadSaveStep').disabled=true;status.textContent='Showing the last valid solid. Rebuild to check your changes.'}
 $('cadSaveOps').onclick=()=>save('construction.json',JSON.stringify(current.model,null,2))
 $('cadSaveStep').onclick=()=>save('assembly.step',Uint8Array.from(atob(current.step),c=>c.charCodeAt(0)))
 button.onclick=async()=>{
  button.disabled=true;$('openGenerated').disabled=true;source.readOnly=true;status.textContent='Rebuilding solid and checking port gaps…'
  try{const r=await api('construction',{action:'cadReview',model:JSON.parse(source.value)});if(!closed)show(r)}
  catch(e){status.textContent='Rebuild stopped. '+e.message}
  finally{button.disabled=false;source.readOnly=false}
 }
 $('modal').addEventListener('close',()=>{closed=true;window.removeEventListener('resize',resize);controls.dispose();mesh.geometry.dispose();material.dispose();rend.dispose();rend.forceContextLoss()},{once:true})
 show(data)
}
$('lastDraft').onclick=async()=>{
 try{const d=await api('lastDraft');if(d.cadOnly)solidReview(d);else showProposal(d)}
 catch(e){designError(e)}
}
function changesReview(data,rev){
 const d=data.project,model=d.construction
 validate(d)
 modal(data.changes?'Review proposed changes':'Review editable design','<button class="primary wide" id="openGenerated">Open in CAD</button><div id="aiReview"></div><p>Mesh and terminal checks cannot establish antenna performance. The current project remains unchanged until you apply.</p><button id="acceptDrawing" class="primary wide">Apply to workspace</button><button id="cancelDrawing" class="wide">Discard</button>')
 openGeneratedCAD($('openGenerated'),()=>({name:d.name,construction:d.construction,freq:d.freq,z0:d.z0,res:d.res,span:d.span,steps:d.steps}))
 const area=$('aiReview')
 const option=document.createElement('label')
 const play=document.createElement('input');play.type='checkbox';play.style.width='auto'
 play.checked=!matchMedia('(prefers-reduced-motion: reduce)').matches
 option.append(play,' Watch construction replay after applying')
 area.after(option)
 const line=(str,bold=false)=>{const p=document.createElement(bold?'strong':'p');p.textContent=str;p.style.cssText='display:block;white-space:pre-wrap;overflow-wrap:anywhere;margin:9px 0';area.append(p)}
 line(d.name+' · '+d.freq+' GHz · '+data.verification,true)
 if(!data.changes)line(data.assumptions)
 else line('Review the updated dimensions below. Previous simulation results will be out of date.')
 for(const c of data.changes||[])line(c.action+' '+c.target+'  '+c.values.join(' '),true)
 for(const v of model.variables){
  const prev=project.construction?.variables.find(x=>x.id===v.id)
  line(v.id+'  '+(data.changes&&prev&&prev.value!==v.value?prev.value+' → ':'')+v.value+' '+v.unit+(v.high>v.low?'   ['+Number(v.low.toPrecision(7))+' … '+Number(v.high.toPrecision(7))+']':'  locked'))
 }
 const list=document.createElement('details'),caption=document.createElement('summary'),ops=document.createElement('pre')
 caption.textContent=model.operations.length+' operations · inspect geometry'
 ops.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere';ops.textContent=model.operations.map(o=>[o.id,o.tool,...o.refs,...o.args].join(' ')).join('\n')
 list.append(caption,ops);area.append(list)
 for(const op of data.trace||[])if(op.errorBoundMM!=null)line(op.id+' · analytic exponential edge · '+op.segments+' segments · interpolation error at most '+op.errorBoundMM.toPrecision(4)+' mm')
 for(const item of data.measurements||[])line(item.check+' · measured '+item.actual+' · requested '+item.required)
 for(const check of data.launchChecks||[])line(check)
 for(const reason of data.repairs||[])line('Earlier draft rejected · '+reason)
 for(const warning of data.warnings)line(warning)
 if(d.designSpec?.paper)sourceReview(data)
 $('cancelDrawing').onclick=()=>{$('modal').close();answer.textContent='Proposal discarded.'}
 $('acceptDrawing').onclick=()=>{
  if(revision!==rev||blocked()){line('Workspace changed. Request a new preview.',true);return}
  const id=project.objects[selected]?.operationId
  const prior=new Map()
  for(const o of project.objects){const k=o.operationId;prior.set(k,[...(prior.get(k)||[]),o])}
  const edits=data.changes?new Set(d.objects.filter(o=>!(prior.get(o.operationId)||[]).some(v=>JSON.stringify(v)===JSON.stringify(o))).map(o=>o.operationId)):null
  const animate=play.checked
  set(d,Math.max(0,d.objects.findIndex(x=>x.operationId===id)),true,false)
  if(animate)requestAnimationFrame(()=>{if(project===d&&!blocked())replay(edits)})
  $('modal').close();editBrief='';switchMode(true);briefInput.value='';$('designGHz').value=d.freq
  answer.textContent='Applied. Ask for another change or use Undo.'
 }
}
const paperDesign=paperPicker
const designRow=designer.closest('.designRow')
designRow.after(answer)
answer.setAttribute('aria-live','polite')
answer.style.cssText='font-size:14px;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere'
const jobBox=document.createElement('dialog')
jobBox.id='designActivity'
jobBox.style.cssText='width:min(460px,90vw);padding:24px;background:#10223c;color:#fff;border:1px solid #5678a4;border-radius:16px;box-shadow:0 16px 65px #00132f55'
jobBox.innerHTML='<h2 id="activityTitle" style="margin:0 0 12px;color:white"></h2><progress style="width:100%;accent-color:#69e8d2"></progress><p role="status" id="activityPhase" style="color:#eff7ff;font-size:16px;line-height:1.5;overflow-wrap:anywhere"></p><p id="activityNote" style="color:#c5dbfa;line-height:1.5"></p><div class="row"><button id="activitySettings">Connections</button><button class="primary" id="activityHide">Hide progress</button></div>'
jobBox.setAttribute('aria-labelledby','activityTitle')
document.body.append(jobBox)
$('activityHide').onclick=()=>jobBox.close()
$('activitySettings').onclick=()=>{jobBox.close();menu.click()}
function activity(message,failed=false){
 $('activityTitle').textContent=failed?'Design stopped':'Creating your design'
 $('activityPhase').textContent=answer.textContent=message
 $('activityNote').textContent=failed?'Your brief and workspace are unchanged. Review the message above before trying again.':'Your workspace stays unchanged until you review and apply the drawing. Hiding this window keeps the request running.'
 jobBox.querySelector('progress').hidden=failed
 $('activitySettings').hidden=!failed
 $('activityHide').textContent=failed?'Back to brief':'Hide progress'
 if(!jobBox.open&&!$('modal').open)jobBox.showModal()
}
function designError(e){
 const reason=e.message||String(e)
 activity(/failed to fetch/i.test(reason)?'Lost contact with ButterflAI. Check that the desktop app is running before retrying.':reason,true)
}
let checking=false
designer.onclick=async()=>{
 if(checking||editBusy)return
 checking=true
 designer.disabled=true
 designer.textContent='Checking…'
 answer.textContent='Checking your brief and frequency…'
 try{await submitAgent(false)}
 catch(e){designError(e)}
 finally{
  checking=false
  if(!editBusy){designer.disabled=false;designer.textContent=editing?'Preview edit':'Design'}
  if(answer.textContent.startsWith('Checking your brief'))answer.textContent='No request sent. Review your brief and try again.'
  if(!$('modal').open&&answer.textContent)answer.scrollIntoView({block:'nearest'})
 }
}
async function submitAgent(original){
 if(editBusy||blocked()){answer.textContent='Finish the active job first.';return}
 if(select.value==='blueprint')return originalDesign()
 if(!preview&&!original&&!editing&&onlineModel()&&briefInput.value.trim())return paperDesign()
 const prompt=briefInput.value.trim(),rev=revision,provider=select.value
 if(prompt.length<3){answer.textContent='Enter a design request.';return}
 if(editing&&!project.construction){answer.textContent='Open Operations and build the current model to enable linked edits.';return}
 const freq=editing?project.freq:val('designGHz')
 const band=!editing&&($('bandLo').value||$('bandHi').value)?[+$('bandLo').value,+$('bandHi').value]:null
 if(!freq){answer.textContent='Enter a center frequency in GHz, for example 3.2.';$('designGHz').focus();return}
 if(band&&!(band[0]>0&&band[1]>band[0])){$('sweepChoice').open=true;answer.textContent='Enter both frequencies in GHz with Lower below Upper, or clear both to design at the center frequency.';return}
 if(editing&&onlineModel()&&!confirm('Send the current operations, dimensions, recent edits and this request to '+select.selectedOptions[0].textContent+'?'))return
 const args={prompt,freq,provider,band,...window.prepareDraft()}
 if(!editing){
  if(freq<.01||freq>300||band&&(band[0]<.01||band[1]>300)){
   $('sweepChoice').open=true
   answer.textContent='Enter frequencies between 0.01 and 300 GHz.';return
  }
  if(band){
   const half=(band[1]-band[0])/(band[1]+band[0])
   args.freq=(band[0]+band[1])/2
   if(half<.1-1e-12||half>.85+1e-12){args.band=null;args.centerOnly=true}
  }else args.centerOnly=true
 }
 if(!editing&&args.reference&&!confirm('Send these reference notes to '+select.selectedOptions[0].textContent+'?\n\n'+args.reference))return
 if(!editing){
  try{
   const spec=await api('designer',{action:'requirements',prompt})
   if(rev!==revision||prompt!==briefInput.value.trim()||select.value!==provider||blocked())return
   answer.textContent='Review the requirements to start generation.'
   if(!await reviewTests(spec,provider,args.freq,args.band,args.repair,args.centerOnly&&band)){
    answer.textContent='Review closed. No generation request sent.';return
   }
   if(rev!==revision||prompt!==briefInput.value.trim()||provider!==select.value||blocked())return
   args.confirmed=spec.tests
  }catch(e){designError(e);return}
 }
 if(editing)Object.assign(args,{action:'edit',project,revision:project.constructionHash,selected:project.objects[selected]?.operationId})
 const controls=[designer,select,$('connections'),$('providerCheck'),$('agentEdit'),$('addPaper'),$('research')]
 editBusy=true;controls.forEach(b=>b.disabled=true)
 const start=Date.now()
 designer.textContent='Working…'
 args.job=crypto.randomUUID()
 let polling=false,phase=provider==='chatgpt'?'Checking Codex sign-in':'Preparing request'
 activity(phase+'…')
 const tick=async()=>{
  if(polling)return
  polling=true
  try{const data=await api('agentStatus',{job:args.job});if(data.phase)phase=data.phase}catch(e){}finally{polling=false}
  if(!editBusy||activeJob!==args.job)return
  designer.textContent='Working · '+Math.floor((Date.now()-start)/1000)+' s'
  const seconds=Math.floor((Date.now()-start)/1000)
  const status=phase.replace('Planning','Waiting for geometry').replace('Repairing','Revising geometry')
  $('activityPhase').textContent=answer.textContent=status+' · '+select.selectedOptions[0].textContent+' · '+seconds+' s'
 }
 activeJob=args.job
 tick();const timer=setInterval(tick,1000)
 try{
  if(provider==='chatgpt'){
   const info=await api('providers')
   connectionNote.textContent=info.codexMessage
   if(!info.chatgpt)throw Error(info.codexMessage)
   phase='Sending request to Codex'
  }
  const data=await api('designer',args)
  jobBox.close()
  if(revision!==rev||provider!==select.value||prompt!==briefInput.value.trim()||blocked()||$('modal').open||(!editing&&freq!==val('designGHz'))){answer.textContent='Workspace changed. Use Last draft to inspect.';return}
  if(data.cadOnly){answer.textContent='CAD available · simulation blocked. Reopen with Last draft.';solidReview(data);return}
  answer.textContent='Ready for review.';changesReview(data,rev)
 }catch(e){designError(e)}
 finally{clearInterval(timer);editBusy=false;controls.forEach(b=>b.disabled=false);designer.textContent=editing?'Preview edit':'Design'}
}
$('autoSize').closest('label').hidden=true
$('autoSize').checked=false
displayAgent()



const edition=document.createElement('div')
edition.style.cssText='font-size:12px;font-weight:600;color:inherit;margin:4px 0'
edition.textContent=preview?'Online preview · Review before solving':'Research · Local and hosted models'
agentPanel.prepend(edition)
if(preview){
 for(const id of ['research','agentTune','ollama','tune'])if($(id))$(id).style.setProperty('display','none','important')
 window.cadTune=()=>notify('Automatic tuning is experimental in the research edition.')
}else{
 $('research').textContent='Research · experimental'
}
const insertRF=document.createElement('button')
insertRF.textContent='RF features';insertRF.id='rfInsert'
agentPanel.append(insertRF)
insertRF.onclick=()=>{
 if(blocked()||editBusy)return
 const tools={line:['Microstrip trace','x y z length substrateHeight Er ohms','0 0 1.6 20 1.6 4.4 50'],taper:['Linear taper','x y z length startWidth endWidth','0 0 0 20 2 9'],slot:['Slotted plate','centerX centerY z length width slotLength slotWidth','0 0 0 25 14 10 2'],fence:['Via fence','x y z depth radius pitch count','0 0 0 1.6 0.2 1 6']}
 if(!preview)tools.transition=['Balanced transition · geometry study','x y z length startWidth endWidth separation returnWidth','0 0 0 24 2 4 1.6 16']
 modal('Insert an RF feature','<p>Append editable geometry to the current drawing. Lengths are in mm. Start a blank project first for standalone features.</p><select id="rfChoice"></select><p id="rfOrder"></p><input id="rfParams" class="wide"><p id="rfExplanation"></p><button id="rfDraw" class="primary wide">Inspect operations</button><p id="rfError"></p>')
 const choice=$('rfChoice')
 for(const [k,v] of Object.entries(tools))choice.add(new Option(v[0],k))
 choice.onchange=()=>{
   const [name,fields,example]=tools[choice.value]
   $('rfOrder').textContent=fields;$('rfParams').value=example
   $('rfExplanation').textContent=({line:'Thin-trace impedance estimate. Add a matching substrate and ground. This creates the trace only.',fence:'Cylinders must touch the intended returns. Check isolation and pitch.',transition:'Two tapered conductors only. This is not a validated balun.',taper:'PEC sheet spreading along X.',slot:'A centered rectangular opening is cut from a PEC plate.'})[choice.value]
 }
 choice.onchange()
 const rev=revision
 $('rfDraw').onclick=async()=>{
   const error=$('rfError')
   try{
    const m=cadFromScene(project)
    const prefix='rf'+(m.operations.length+1)+'_'
    const values=$('rfParams').value.trim().split(/[ ,]+/)
    const packet=await api('designer',{action:'block',tool:choice.value,values,prefix})
    if(!error.isConnected||rev!==revision)return
    m.operations.push(...packet.operations)
    window.editConstruction('source')
    $('cadSource').value=JSON.stringify(m,null,2)
   }catch(e){error.textContent=e.message}
 }
}
}

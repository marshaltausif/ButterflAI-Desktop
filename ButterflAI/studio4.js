// A shared composer, document library and model workspace.
{
const paths={
 home:'M3 10 12 3l9 7v11h-6v-7H9v7H3Z',
 plus:'M12 5v14M5 12h14',open:'M3 19V5h7l2 3h8v3M3 19l3-8h16l-3 8Z',
 cube:'M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5M12 12v10',
 draw:'M4 16 17 3l4 4L8 20l-5 1ZM14 6l4 4M14 20h7',
 plot:'M3 3v17h18M6 10c4 0 3 7 6 7s2-12 9-12',
 clock:'M12 7v5l3 2M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9',
 arrow:'M4 12h16m-6-6 6 6-6 6',
 grid:'M4 4h16v16H4ZM4 12h16M12 4v16',
 ai:'M10 4Q10 13 2 13Q10 13 10 22Q10 13 18 13Q10 13 10 4ZM18 2v7M15 5.5h6',
 file:'M5 3h9l5 5v13H5ZM14 3v6h5M9 14h6m-6 3h4',
 check:'M4 12l5 5L20 6',play:'M6 4l13 8-13 8Z',save:'M4 4h13l3 3v13H4ZM8 4v6h8V4M8 20v-6h8v6'
}
const icon=k=>'<svg class="vIcon" aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>'
const hub=document.createElement('div')
hub.id='hub'
document.body.append(hub)
hub.innerHTML=`<div id="hubHead"><div class="logo"><span class="brand"></span>Butterfl<i>AI</i></div><span class="hTag">Design Studio</span><span id="systemState"></span><button id="hOpen">${icon('open')}Open file</button><button id="resume" class="primary">Workspace ${icon('arrow')}</button></div>
<div id="hubMain">
<div id="createSpace"><div id="newPanel"><h1>Design an antenna</h1><div id="composer"></div></div>
<div id="orb" aria-hidden="true"><canvas id="wings"></canvas></div></div>
<div id="starters">${[['sketchNew','draw','Start drawing','XY, YZ or ZX'],['hCAD','cube','3D CAD','Edit parts and assemblies'],['hSTEP','open','Import STEP','Convert a solid'],['hRuns','plot','Run history','Inspect solver data']].map(([id,k,t,sub])=>'<button id="'+id+'">'+icon(k)+'<div><strong>'+t+'</strong><small>'+sub+'</small></div>'+icon('arrow')+'</button>').join('')}</div>
<div class="recentHead"><h2>Projects</h2><button id="myProjects">Recent</button><button id="sampleProjects">Solved examples</button><input id="filterRecent" type="search" placeholder="Find a project" aria-label="Find a project"></div>
<div id="projectRows"></div></div>`
const guided=$('guided'), place=document.createComment('assistant')
guided.before(place)
$('ollama').hidden=true
document.querySelector('#guided h2').innerHTML=icon('ai')+' Design assistant'
briefInput.insertAdjacentHTML('beforebegin','<select id="provider" aria-label="Design engine"><option value="local">Qwen 3 · Offline</option><option value="chatgpt">ChatGPT · Online</option><option value="api">OpenAI API · Online</option><option value="blueprint">Geometry commands</option></select>')
const provider=$('provider')
const row=guided.querySelector('.designRow')
row.prepend(provider)
$('providerNote').after($('designerAnswer'))
$('providerNote').insertAdjacentHTML('afterend','<div id="designOptions" style="margin-top:9px;font-size:13px"><label style="display:flex;align-items:center;gap:8px;color:inherit"><input type="checkbox" checked id="autoSize" style="width:auto;margin:0">Size with openEMS · up to 7 local solves</label><details id="sweepChoice" style="margin-top:6px"><summary style="cursor:pointer">Frequency band · GHz</summary><div class="pair"><label>Lower<input type="number" step="any" id="bandLo" placeholder="Optional"></label><label>Upper<input id="bandHi" type="number" step="any" placeholder="Optional"></label></div><small>Both edges override center frequency. Sizing compares the worst reflection in the band. Leave blank to target the center only.</small></details></div>')
for(const id of ['bandLo','bandHi'])$(id).oninput=()=>{delete $('bandLo').dataset.auto;if(+$('bandHi').value>+$('bandLo').value&&+$('bandLo').value)$('designGHz').value=(+$('bandHi').value+ +$('bandLo').value)/2}

$('lastDraft').insertAdjacentHTML('beforebegin','<button id="syntax">Syntax</button>')
const notes={local:'Qwen 3 4B runs on this PC. Include dimensions and feed points for best results.',chatgpt:'Sends your brief and frequency using your signed-in Codex account. Uses ChatGPT allowance.',api:'Sends your brief and frequency to OpenAI. Uses your API key and separate API billing.',blueprint:'Local geometry in mm. One command per line. Use wave for the free-space wavelength.'}
let previous='local',commands='',natural=''
function choose(){
 const key=provider.value,cmd=key==='blueprint'
 if(previous==='blueprint')commands=briefInput.value;else natural=briefInput.value
 briefInput.value=cmd?commands:natural;previous=key
 briefInput.maxLength=cmd?16000:1800
 briefInput.placeholder=cmd?'L = 0.23*wave\nwire 0.4 -L 0 0 -1 0 0\nwire 0.4 1 0 0 L 0 0\nport -1 0 0 1 0 0':'Describe the antenna, frequency, materials and feed…'
 briefInput.classList.toggle('commands',cmd)
 $('designOptions').hidden=cmd;$('syntax').hidden=!cmd;$('providerCheck').hidden=cmd
 $('providerNote').textContent=notes[key]
 designer.innerHTML=(cmd?'Build':'Design')+icon('arrow')
 answer.textContent=''
}
provider.onchange=choose;choose()
click('syntax',()=>modal('Geometry commands',`<p>Use mm and degrees. Define dimensions before using them. Write each coordinate as a number or an expression without spaces. The variables wave and freqGHz update when you rebuild.</p><pre style="white-space:pre-wrap;line-height:1.7">L = 0.23*wave
wire 0.4 -L 0 0 -1 0 0
wire 0.4 1 0 0 L 0 0
port -1 0 0 1 0 0

wire radius x y z x y z …
rod x y z x y z radius
box x y z x y z
substrate x y z x y z er loss
sheet XY elevation x y x y x y …
extrude XY elevation height er loss x y x y x y …
helix x y z radius start sweep rise wireRadius segments
array lastPartCount extraCopies dx dy dz</pre><p>Plane options include XY, YZ and ZX. Use zero permittivity for PEC. Array copies include markers in the specified group. Run Verify after making changes.</p>`))
$('topActions').insertAdjacentHTML('afterbegin','<button id="homeBtn" title="Project home" aria-label="Project home">'+icon('home')+'</button>')
$('save').before(Object.assign(document.createElement('button'),{id:'saveCopy',textContent:'Save',title:'Save a new local version'}))
$('save').textContent='Export'
$('explore').after($('list').closest('section'))
$('list').closest('section').id='objectPane'
$('templates').insertAdjacentHTML('beforebegin','<button id="libraryToggle" class="wide">Parametric library</button>')
$('templates').classList.add('folded')
click('libraryToggle',()=>$('templates').classList.toggle('folded'))
$('pickDesign').addEventListener('click',()=>$('templates').classList.remove('folded'))
$('guided').insertAdjacentHTML('afterend','<button id="editSource" class="wide" hidden>Edit geometry commands</button>')
click('editSource',()=>{
 provider.value='blueprint';choose();briefInput.value=project.blueprint; $('designGHz').value=project.freq;briefInput.focus()
})
let timer,backup=Promise.resolve()
const docs=(action,d={})=>api('projects',{action,...d})
function storeDraft(){
 clearTimeout(timer)
 if(!online||!project.objects.length)return backup
 const snapshot=JSON.parse(JSON.stringify(project))
 backup=backup.then(()=>docs('backup',{project:snapshot})).catch(e=>notify('Recovery unavailable · '+e.message))
 return backup
}
function leave(){
 if(hub.hidden)return
 hub.hidden=true;place.after(guided);guided.hidden=mode==='manual'
 document.body.classList.remove('onHome')
}
window.studioReturn=leave
window.studioEdited=()=>{
 leave()
 $('editSource').hidden=!project.blueprint
 clearTimeout(timer);timer=setTimeout(storeDraft,900)
}
let recents=[],examples=false
const examples4=['Split dipole','Triangular bowtie','Open loop'].map((name,i)=>({name,key:String(i),freq:2.45,ports:1,parts:i===2?2:3,sample:true}))
examples4.unshift({name:'Crossed wire pair',key:'two',freq:2.45,ports:2,parts:6,sample:true})
function renderProjects(){
 const rows=$('projectRows'),q=$('filterRecent').value.toLowerCase().trim()
 rows.replaceChildren()
 $('sampleProjects').classList.toggle('active',examples)
 $('myProjects').classList.toggle('active',!examples)
 for(const item of (examples?examples4:recents)){
  if(!item.name.toLowerCase().includes(q))continue
  const b=document.createElement('button')
  const type=item.key==='two'?'Matrix + fields':item.sample?'Qwen · openEMS':item.key==='recovery'?'Auto recovery':'Local version'
  const detail=item.key==='two'?'Screening grid · 20 cells/λ':item.sample?'Screening grid · 16 cells/λ':new Date(item.time*1000).toLocaleString(undefined,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
  b.innerHTML=icon(item.sample?'plot':item.key==='recovery'?'clock':'file')+'<strong>'+esc(item.name)+'</strong><span>'+item.freq+' GHz</span><span>'+item.parts+' objects · '+item.ports+' port'+(item.ports===1?'':'s')+'</span><span>'+type+'</span><small>'+detail+'</small>'+icon('arrow')
  rows.append(b)
  b.onclick=async()=>{
   b.disabled=true
   try{
    if(running||study?.active||portBatch||tuning)throw Error('Finish the active simulation before switching projects.')
    if(item.key==='two'){
     restoreNetwork(JSON.parse(new TextDecoder().decode(Uint8Array.from(atob('CROSSEDNETWORK64'),c=>c.charCodeAt(0)))))
     switchMode('general');size('both');return
    }
    const data=await docs(item.sample?'sample':'read',{key:item.key})
    if(item.sample){result=checkResult(data);set(result.project);meshInfo(result.info);size('both')}
    else set(data)
    switchMode('general')
   }catch(e){notify(e.message)}finally{b.disabled=false}
  }
 }
 if(!rows.children.length)rows.textContent=q?'No matching designs.':'Save a project in the workspace to keep a local version.'
}
async function home(){
 hub.hidden=false;document.body.classList.add('onHome')
 $('composer').append(guided);guided.hidden=false
 $('resume').innerHTML=(project.objects.length?'Resume':'Workspace')+icon('arrow')
 $('systemState').textContent=online?'Local workspace':'File preview'
 $('filterRecent').value='';$('projectRows').replaceChildren()
 try{
  await backup
  recents=online?await docs('list'):[]
  examples=!recents.length;renderProjects()
 }catch(e){$('projectRows').textContent=e.message}
}
$('filterRecent').oninput=renderProjects
click('myProjects',()=>{examples=false;renderProjects()})
click('sampleProjects',()=>{examples=true;renderProjects()})
click('homeBtn',async()=>{await storeDraft();await home()})
click('resume',leave)
click('saveCopy',()=>{
 modal('Save a local version','<label>Project name<input id="versionName" maxlength="120"></label><button class="primary wide" id="versionSave">Save version</button>')
 $('versionName').value=project.name
 click('versionSave',async()=>{
  const name=$('versionName').value.trim()
  if(!name)throw Error('Enter a project name.')
  await docs('save',{project:{...project,name}})
  $('modal').close();notify('Saved · '+name)
 })
})
click('sketchNew',()=>{if(running||study?.active||portBatch||tuning)throw Error('A job is active.');leave();$('blank').click();switchMode('manual')})
click('hCAD',async()=>{leave();await openCAD()})
click('hSTEP',()=>{leave();$('kernel').click()})
click('hOpen',()=>$('open').click())
click('hRuns',()=>{leave();$('ledger').click()})
$('openParts').textContent='Objects'
$('openDetails').textContent='Inspect'
$('verify').innerHTML=icon('check')+' Verify'
$('general').textContent='Model'
$('manual').textContent='Sketch'
$('expert').textContent='Analysis'
$('nativeTab').title='Edit active geometry in the integrated FreeCAD workspace'
$('hCAD').title='Opens the current design. For a new document use File → New in CAD.'
$('list').closest('section').querySelector('h3').textContent='Objects'
$('explore').before($('manualTools'))
$('manualTools').hidden=mode!=='manual'
$('manual').insertAdjacentHTML('afterend','<button id="assistNav">Assistant</button>')
click('assistNav',()=>{switchMode('general');guided.scrollIntoView({block:'start'});briefInput.focus({preventScroll:true})})
$('editSource').addEventListener('click',()=>{switchMode('general');briefInput.focus()})
$('results').insertAdjacentHTML('beforebegin','<div id="resizeBar"><span id="dockLabel">Solver results</span><div><button id="modelOnly">Model</button><button id="both">Split</button><button id="plotOnly">Plots</button></div></div>')
const panel=$('results').parentElement
function size(id){
 panel.dataset.layout=id
 for(let k of ['modelOnly','both','plotOnly'])$(k).classList.toggle('sel',k===id)
 if(id==='plotOnly')$('results').scrollTop=0
 if(id!=='modelOnly'&&result)requestAnimationFrame(()=>{if(panel.dataset.layout!=='modelOnly')plot(true)})
}
for(let k of ['modelOnly','both','plotOnly'])click(k,()=>size(k))
let seen
window.refreshLayout=()=>{
 const old=result&&JSON.stringify(result.project)!==JSON.stringify(project)
 $('dockLabel').textContent=old?'Previous results · model changed':result?'Solver results · '+result.project.name:'Solver results'
 if(old&&seen!==result)size('both')
 else if(old||!result)size('modelOnly')
 else if(seen!==result||panel.dataset.layout==='modelOnly')size('both')
 seen=result
}
window.refreshLayout()
let resized
window.addEventListener('resize',()=>{clearTimeout(resized);resized=setTimeout(()=>{if(result&&panel.dataset.layout!=='modelOnly')plot(true)},150)})
const field=$('wings')
function drawField(){
 const w=field.clientWidth,h=field.clientHeight
 if(!w||!h)return
 const g=field.getContext('2d'),scale=Math.min(2,devicePixelRatio||1)
 field.width=w*scale;field.height=h*scale;g.scale(scale*w/660,scale*h/420)
 for(let band=0;band<3;band++){
  const colors=[['#a3ecff00','#54caff','#2459ed','#7c53f8','#b0c7ff'],['#ffffff00','#c3aeff','#7366f9','#4ba8ff','#00cfee'],['#ffffff00','#96ebff','#4277ff','#2838c3','#80ccff']][band]
  let grad=g.createLinearGradient(0,0,640,0)
  colors.forEach((c,i)=>grad.addColorStop(i/4,c))
  for(let i=0;i<91;i++){
   let t=i/90,v=t-.5
   g.beginPath()
   if(band===0){
    g.moveTo(-60,200+65*v)
    g.bezierCurveTo(120,390-120*t,215,420-495*t,370,236+58*v)
    g.bezierCurveTo(473,330+153*v,552,20-180*v,745,32+60*v)
   }else if(band===1){
    g.moveTo(-10,245+51*v)
    g.bezierCurveTo(170,150+380*t,226,-92+225*t,393,169+86*t)
    g.bezierCurveTo(520,365-221*t,545,421-265*t,745,221-130*t)
   }else{
    g.moveTo(-10,324+95*v)
    g.bezierCurveTo(170,308+135*v,256,232+296*v,395,194+46*v)
    g.bezierCurveTo(566,107-214*v,550,60+513*v,734,173-87*v)
   }
   g.globalAlpha=.19+.58*Math.pow(Math.sin(t*Math.PI*2+band),4)
   g.strokeStyle=grad;g.lineWidth=.85;g.stroke()
  }
 }
}

new ResizeObserver(drawField).observe(field)
home()
}


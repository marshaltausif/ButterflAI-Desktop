// Command ribbon and model-space drafting aids
const deck=document.createElement('div')
deck.id='deck'
document.querySelector('header').after(deck)
deck.innerHTML='<div id="tabs"></div><div id="toolsLine"></div>'
const fcButton=document.createElement('button')
fcButton.id='freeCAD';fcButton.hidden=true;document.body.append(fcButton)
click('freeCAD',()=>{
 modal('CAD snapshots', '<button class="primary wide" id="fcOpen">Resume CAD workspace</button><p>Save your editable .FCStd in FreeCAD. Select final solid bodies in the tree. Use Assign EM material for substrates. Unassigned bodies default to PEC.</p><p>For a lumped feed, Ctrl-select two vertices across an axis-aligned gap and choose Feed from vertices. Recreate markers after moving terminals. Select the bodies and markers together, then Send selection to Studio.</p><button class="wide" id="fcRefresh">Refresh snapshots</button><label>Local snapshot<select id="fcPick"></select></label><p id="fcParts"></p><div class="pair"><label>Strip pitch · mm<input type="number" min=".001" step="any" value="0.5" id="fcPitch"></label><label>Frequency · GHz<input type="number" min=".01" step="any" id="fcFreq"></label></div><button class="wide" id="fcConvert">Prepare solver geometry</button><p id="fcState"></p><button id="fcUse" class="wide primary" disabled>Replace geometry · keep solver settings</button><p>Import uses a static copy. Check thin features and gaps. Small volume differences do not prove connectivity. Use Verify before solving.</p>')
 const pick=$('fcPick'),status=$('fcState'),use=$('fcUse'),list=$('fcParts'),pitch=$('fcPitch'),freq=$('fcFreq')
 freq.value=project.freq
 let views=[],prepared=null,rev=0
 const reset=()=>{rev++;use.disabled=true;prepared=null;status.textContent=''}
 function show(){
  reset()
  const view=views[pick.selectedIndex]
  const source=view?.settings
  freq.value=source?.freq??project.freq
  use.textContent=source?.freq?'Apply geometry and CAD settings':'Apply geometry with current settings'
  list.textContent=view?view.parts.map(p=>p.name+' · '+(p.type==='port'?'feed':p.er?'εᵣ '+p.er+' / tan δ '+p.loss:'PEC')).join('   |   '):'No local snapshots yet.'
 }
 pick.onchange=show;pitch.oninput=freq.oninput=reset
 $('fcOpen').onclick=async()=>{try{await api('freecad',{action:'open'});status.textContent='Use Send selection to Studio in the CAD panel.'}catch(e){status.textContent=e.message}}
 $('fcRefresh').onclick=async()=>{
  reset()
  try{views=await api('freecad',{action:'list'});pick.replaceChildren();for(const v of views)pick.add(new Option(v.document+' · '+v.key,v.key));show()}catch(e){status.textContent=e.message}
 }
 $('fcRefresh').click()
 const prepare=$('fcConvert')
 prepare.onclick=async()=>{
  reset();const token=rev,v=views[pick.selectedIndex]
  if(!v){status.textContent='Send a selection first.';return}
  prepare.disabled=true
  try{
   status.textContent='Checking STEP solids and converting each body…'
   const r=await api('freecad',{action:'convert',key:v.key,pitch:+pitch.value})
   if(rev!==token||!pick.isConnected)return
   const d=v.settings?.freq?{}:clone(project)
   for(const k of ['freq','res','steps','span','z0','boundary','meshPolicy'])if(v.settings?.[k]!==undefined)d[k]=v.settings[k]
   for(const k of ['bodies','recipe','solidRecipe','variables','research'])delete d[k]
   Object.assign(d,{name:v.document,objects:r.objects,active:1,freq:+freq.value,freeCAD:{snapshot:v.key,pitch:+pitch.value,stats:r.stats}})
   validate(d)
   status.textContent=d.freq+' GHz · '+d.res+' cells/λ · '+d.steps+' steps · '+d.z0+' Ω · '+r.stats.map(s=>s.name+' · '+s.count+' strips · volume Δ '+s.error.toFixed(2)+'%').join(' | ')+' · '+d.objects.filter(o=>o.type==='port').length+' feeds. Review the model before solving.'
   prepared=d;use.disabled=false
  }catch(e){status.textContent=e.message}finally{prepare.disabled=false}
 }
 click('fcUse',()=>{if(prepared){set(prepared,0,true);rememberCAD(prepared,transferDoc);$('modal').close()}})
})


const direct=document.createElement('button')
direct.id='cadView';direct.hidden=true;document.body.append(direct)
click('cadView',()=>$('nativeTab').click())
const groups={
 Model:[['Edit copy in CAD','toCAD'],['Snapshots','freeCAD'],['Blank','blank'],['Dimensions','recipe'],['Substrates','stock'],['Solid / STEP','kernel'],['Move / rotate','motion'],['Array','patternCAD'],['XYZ','create']],
 Draw:[['Wire',2],['Disk / ring','disk'],['Board','stack'],['Box',0],['Polygon',1],['Cylinder',3],['Port',4],['Finish','finish'],['Cancel','abort'],['XYZ','create']],
 Simulation:[['Driven FEM','femStart'],['Domain','domain'],['Grid settings','meshPrefs'],['Inspect grid','mesh'],['Refine','refine'],['Matrix','matrix'],['Modes & lines','guide']],
 Results:[['Analytical lab','analytical'],['Reports','reports'],['Fields & gain','radiation'],['Run history','ledger'],['Rank','findDesign'],['Studies','showcase'],['Import','loadrun']]
}
function tab(name){
 for(const b of $('tabs').children)b.classList.toggle('chosen',b.textContent===name)
 $('toolsLine').replaceChildren()
 for(const [title,id] of groups[name]){
 let b=document.createElement('button');b.textContent=title
 b.onclick=()=>{if(typeof id==='number')$('brushes').children[id].click();else if(id==='reports')reports();else $(id)?.click()}
 $('toolsLine').append(b)
 }
 if(name==='Draw')$('manualTools').scrollIntoView({block:'start'});if(name==='Model')document.querySelector('main aside').scrollTop=0
}
for(let name in groups){let b=document.createElement('button');b.textContent=name;b.onclick=()=>name==='Draw'&&mode!=='manual'?switchMode('manual'):name==='Model'&&mode==='manual'?switchMode('general'):tab(name);$('tabs').append(b)}
$('tabs').insertAdjacentHTML('beforeend','<label><input type="checkbox" id="capture"> Fields + gain</label><button id="verify">✓ Verify design</button><button class="primary" id="launch">Run 3D</button>')
$('launch').onclick=()=>$('solve').click()
new MutationObserver(()=>$('launch').textContent=$('solve').textContent).observe($('solve'),{childList:true})
function syncDeck(){
 if($('pecGoal'))syncGoal();$('capture').checked=!!project.fields
 $('capture').disabled=project.boundary==='closed'
 $('capture').parentNode.title=$('capture').disabled?'Choose Open air in Domain':'Record far field and XZ slices at center frequency'
}
$('capture').onchange=()=>set({...project,fields:$('capture').checked},selected,false)
$('brushes').before(Object.assign(document.createElement('div'),{id:'aids',innerHTML:'<label><input type="checkbox" checked id="magnet"> Ends + midpoints</label> <label><input type="checkbox" id="ortho"> 90°</label><small>Shift locks an axis · Alt skips object snaps · Backspace removes a point</small>'}))
$('manualTools').hidden=false
syncDeck();tab('Model')
let snapHint=''
function assist(e,p,i,j,k,s){
 let q=p.toArray(),a=path.at(-1),lock=a&&($('ortho').checked||e.shiftKey)&&['wire','polygon','port'].includes(brush),fixed=lock?(Math.abs(q[i]-a[0])>Math.abs(q[j]-a[1])?1:0):-1
 let best=11*(camera.top-camera.bottom)/camera.zoom/canvas.clientHeight,hit=null
 snapHint='Grid'
 function point(v,label){
 if(Math.abs(v[k]-val('plane'))>1e-6)return
 let u=[v[i],v[j]]
 if(fixed>=0&&Math.abs(u[fixed]-a[fixed])>1e-7)return
 let dist=Math.hypot(q[i]-v[i],q[j]-v[j])
 if(dist<best){best=dist;hit=u;snapHint=label}
 }
 function edge(x,y){point(x,'End');point(y,'End');point(x.map((t,l)=>(t+y[l])/2),'Midpoint')}
 if($('magnet').checked&&!e.altKey){
 for(const o of project.objects){
 if(o.type==='box'){
 for(let n=0;n<8;n++)for(let l=0;l<3;l++)if(!(n&(1<<l))){
 let x=o.a.map((t,m)=>n&(1<<m)?o.b[m]:t),y=x.slice();y[l]=o.b[l];edge(x,y)}
 }else if(o.type==='polygon'){
 o.pts.forEach((v,m)=>{let u=o.pts[(m+1)%o.pts.length],z=o.z+(o.h||0);edge([...v,o.z],[...u,o.z]);edge([...v,z],[...u,z]);edge([...v,o.z],[...v,z])})
 }else if(o.pts){for(let m=1;m<o.pts.length;m++)edge(o.pts[m-1],o.pts[m])}
 else edge(o.a,o.b)
 }
 }
 let v=hit||[i,j].map(l=>+(Math.round(q[l]/s)*s).toFixed(7))
 if(fixed>=0){v[fixed]=a[fixed];snapHint+=' · Ortho'}
 if(a){let dx=v[0]-a[0],dy=v[1]-a[1];snapHint+=' · '+Math.hypot(dx,dy).toFixed(3)+' mm · '+(Math.atan2(dy,dx)*180/Math.PI).toFixed(1)+'°'}
 return v
}
document.addEventListener('keydown',e=>{if(brush&&e.key==='Backspace'&&!e.target.matches('input,textarea,select')&&!$('modal').open){e.preventDefault();path.pop();preview(path);$('tip').textContent=path.length+' points'}})
click('verify',()=>verifyDesign(false))
async function verifyDesign(run){
 if(brush&&path.length)throw Error('Finish or cancel the sketch first.');let snapshot=clone(project),stamp=JSON.stringify(snapshot),r
 try{validate(snapshot)
 const state=await api('state')
 if(!state.available)throw Error('Local openEMS executable unavailable.')
 modal('Verifying the solver mesh','<p>Building the native operator and checking feed contacts…</p>');r=await api('verify',snapshot);if(!$('modal').open)return
 if(r.info.cells>5000000)throw Error('Local limit of five million nodes exceeded. Adjust spacing or export XML.')}
 catch(err){modal('Blocked · design verification','<p>'+esc(err.message)+'</p><p>Check the local bridge, dimensions, feed contacts, material values and grid limits. Correct the issue and verify again.</p>');return}
 let info=r.info,v=r.report,notes=[...v.errors,...v.warnings,...info.warnings]
 meshInfo(info)

 modal(v.errors.length?'Blocked · native contact check':notes.length?'Review before solving':'Input checks passed',
 '<p>'+esc(snapshot.name)+' · '+snapshot.objects.length+' objects · '+snapshot.objects.filter(o=>o.type==='port').length+' feed(s)</p><p>✓ Compiled solver input · nominal port contacts checked<br>✓ Grid '+info.shape.join(' × ')+' · '+info.cells.toLocaleString()+' nodes<br>'+snapshot.steps+' steps maximum · '+(snapshot.boundary==='closed'?'Closed PEC':'Open air')+'</p><p>'+(snapshot.fields?'Capture requested at '+snapshot.freq+' GHz':'Port data only. Enable Fields + gain before solving for radiation.')+'</p>'+notes.map(x=>'<p style="color:#ffc685">⚠ '+esc(x)+'</p>').join('')+'<p>Inspect feed continuity on the mesh. Decay, grid convergence and physical accuracy cannot be confirmed before the solve.</p><div class="row"><button id="seeGrid">Inspect grid</button><button id="editBC">Domain</button><button class="primary" id="commitSolve">'+(notes.length?'Run with warnings':'Start solve')+'</button></div>')
 visualCheck(v,snapshot);$('commitSolve').disabled=!!v.errors.length;click('seeGrid',()=>$('mesh').click());click('editBC',()=>$('domain').click())
 click('commitSolve',async()=>{
 if(running||stamp!==JSON.stringify(project))throw Error('Busy or design changed. Verify again.')
 $('commitSolve').disabled=true
 $('modal').close()
 meshInfo(await api('run',snapshot));running=true;await poll()
 })
}

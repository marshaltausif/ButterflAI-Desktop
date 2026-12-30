function toolGlyph(id){
 const icons={
 5:'M4 17h3v3H4zM17 4h3v3h-3zM7 17 17 7',6:'M2 16 9 5l13 3-7 11z',
 blank:'M6 3h8l4 4v14H6z M14 3v5h4M9 14h6m-3-3v6',
 cadEdit:'m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
 expressions:'M4 17h4l4-11h5M6 10h8m1 5 5 5m0-5-5 5',
 motion:'M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3M19 9l3 3-3 3',
 patternCAD:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 stock:'M3 7h18v10H3zM3 11h18M3 14h18',
 cadStep:'M12 2v13m-5-5 5 5 5-5M4 14v6h16v-6',
 freeCAD:'M5 6h14v15H5zM8 3h8M8 10h8M8 14h5',
 1:'M4 19 7 4l14 6-3 10z',2:'M3 17h3v3H3zM18 3h3v3h-3zM6 17l5-8 4 4 3-7',
 3:'M4 6a8 3 0 1 0 16 0a8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6',
 4:'M3 4v16m18-16v16M6 12h12m-4-4 4 4-4 4',
 disk:'M21 12a9 9 0 1 0-18 0a9 9 0 1 0 18 0M16 12a4 4 0 1 0-8 0a4 4 0 1 0 8 0',
 finish:'m4 12 5 6L20 6',abort:'M5 5l14 14M5 19 19 5',mesh:'M3 3h18v18H3zM3 9h18M3 15h18M9 3v18M15 3v18',
 meshPrefs:'M3 7h5m4 0h9M3 17h11m4 0h3M8 5h4v4H8zM14 15h4v4h-4z',
 reports:'M3 4v16h18M6 13l3-4 5 7 6-10',launch:'M7 4v16l13-8z',verify:'M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 12l3 3 5-6'
 }
 const line=icons[id]||icons[{stack:'stock',feedSetup:4,guide:'stock',matrix:'patternCAD',refine:'mesh',ledger:'freeCAD',findDesign:'reports',loadrun:'cadStep',analytical:'expressions',radiation:'disk',create:'motion',showcase:'patternCAD'}[id]]||'m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10'
 return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+line+'"/></svg>'
}
let checkedModel=null
$('expressions').before(Object.assign(document.createElement('button'),{id:'cadEdit',innerHTML:toolGlyph('cadEdit')+' Operations'}))
$('expressions').textContent='ƒx  Variables'
$('expressions').after(Object.assign(document.createElement('div'),{id:'cadFeatures'}))
$('explore').insertAdjacentHTML('afterend','<button id="cadStep" hidden>STEP</button>')
$('mesh').parentNode.insertAdjacentHTML('beforebegin','<label id="cpuBox">CPU threads<select id="cadCPU"><option>1</option><option>2</option><option>4</option><option>6</option></select></label>')
$('view').insertAdjacentHTML('beforeend','<div id="cadStart"><div>Start a model</div><button id="cadSketch">'+toolGlyph(2)+' Sketch</button><button id="cadNew">'+toolGlyph('cadEdit')+' Operations</button></div>')
$('verify').insertAdjacentHTML('beforebegin','<span id="cadState"></span>')
$('verify').insertAdjacentHTML('afterbegin',toolGlyph('verify'))
$('solve').textContent='Simulate'
$('cadCPU').onchange=()=>set({...project,threads:Number($('cadCPU').value)},selected,false)
click('cadEdit',()=>editConstruction())
click('cadSketch',()=>switchMode('manual'))
click('cadNew',()=>editConstruction())
click('cadStep',async()=>{
 const d=clone(project)
 if(!d.objects.length)throw Error('Add geometry before exporting.')
 notify('Preparing STEP geometry…')
 const a=d.construction?await api('construction',{action:'step',project:d}):await api('solid',{assembly:d})
 save(d.name+'.step',Uint8Array.from(atob(a.step),c=>c.charCodeAt(0)));notify(a.count+' shapes exported. Ports stay in the project.')
})
function cadStatus(){
 const t=$('cadState'),valid=checkedModel?.stamp===JSON.stringify(project)
 t.textContent=valid?checkedModel.text:project.objects.length?'Unchecked':'No model'
 t.dataset.level=valid?checkedModel.level:'idle'
}
function groupCADOutputs(){
 const list=$('list'),groups=new Map()
 if(list.querySelector('details'))return
 for(const [i,o] of project.objects.entries()){
  const id=o.cadSource||(project.construction&&o.operationId)
  if(!id)continue
  if(!groups.has(id))groups.set(id,[])
  groups.get(id).push(i)
 }
 for(const [id,indices] of groups){
  if(indices.length<2)continue
  const details=document.createElement('details'),summary=document.createElement('summary')
  summary.textContent=project.objects[indices[0]].name+' · '+indices.length+' elements'
  details.className='cadBodyGroup';details.open=indices.includes(selected)
  $('part'+indices[0]).before(details);details.append(summary)
  indices.forEach((i,n)=>{const row=$('part'+i);row.querySelector('span').textContent='Element '+(n+1);details.append(row)})
 }
}
window.cadRefresh=()=>{
 groupCADOutputs()
 const m=project.construction,tree=$('cadFeatures')
 $('cadCPU').value=String(project.threads||2);cadStatus()
 $('cadStart').hidden=!!project.objects.length||mode==='manual'
 tree.replaceChildren();tree.hidden=!m
 if(!m)return
 const details=document.createElement('details')
 details.open=m.operations.length<=10
 const summary=document.createElement('summary');summary.textContent='History · '+m.operations.length+' operations'
 details.append(summary)
 for(const [i,o] of m.operations.entries()){
  const b=document.createElement('button')
  b.innerHTML='<small>'+String(i+1).padStart(2,'0')+'</small><span>'+esc(o.id)+'</span><small>'+esc(cadLabel(o.tool))+'</small>'
  b.title=o.refs.join(' + ')||o.args.join(', ')
  b.onclick=()=>editConstruction('history',o.id)
  details.append(b)
 }
 tree.append(details)
}
queueMicrotask(()=>window.cadRefresh())
window.cadTune=async()=>{
 try{
 const d=clone(project),m=d.construction,rev=revision,vars=m.variables.filter(v=>v.high>v.low)
 if(!vars.length)throw Error('Define variables with different min and max values in Operations.')
 if(d.objects.filter(o=>o.type==='port').length!==1)throw Error('Use Full matrix for multiport models. Automatic sizing requires one port.')
 modal('Tune dimensions','<p>Choose dimensions to vary within their bounds. The solver checks center or worst sampled reflection and repeats candidates on a finer grid.</p><div id="cadChoices">'+vars.map((v,i)=>'<label><input type="checkbox" checked value="'+i+'"> '+esc(v.id)+' · '+v.value+' '+esc(v.unit)+' ('+v.low+' – '+v.high+')</label>').join('')+'</div><label><input type="checkbox" checked id="cadWide"> Optimize across sweep</label><button class="primary wide" id="cadSize">Verify and start sizing</button>')
 click('cadSize',async()=>{
 const keys=Array.from($('cadChoices').querySelectorAll('input:checked')).map(e=>vars[Number(e.value)].id),wide=$('cadWide').checked
 if(!keys.length)throw Error('Select a free dimension.')
 const b=$('cadSize');b.disabled=true
 const {report}=await api('verify',d)
 if(revision!==rev||!b.isConnected||!$('modal').open)return
 if(report.errors.length)throw Error(report.errors.join(' '))
 if(report.warnings.length&&!confirm(report.warnings.join('\n')+'\nProceed with exploratory sizing?')){b.disabled=false;return}
 $('modal').close();$('autoSize').checked=true
 await initialSize({project:d,dimensions:keys,wide},report)
 })
 }catch(e){notify(e.message)}
}
async function cadVerify(run){
 if(running)throw Error('Stop the current solve before verifying a different setup.')
 const d=clone(project),stamp=JSON.stringify(d),ports=d.objects.filter(o=>o.type==='port')
 modal(run?'Simulation setup':'Verify model','<div id="validation"><div id="cadWait">Checking geometry and sampling the openEMS grid…</div></div>')
 const panel=$('validation')
 let report=null,info=null,errors=[],warnings=[]
 try{
  validate(d)
  if(!d.objects.length)throw Error('Draw or import geometry before verification.')
  if(!ports.length)throw Error('Add a feed between two conductor terminals before simulation.')
  const r=await api('verify',d);report=r.report;info=r.info
  errors=report.errors;warnings=[...new Set([...info.warnings,...report.warnings])]
 }catch(e){errors=[e.message]}
 if(!panel.isConnected||!$('modal').open||stamp!==JSON.stringify(project))return
 const level=errors.length?'blocked':warnings.length?'review':'ready'
 checkedModel={stamp,level,text:{blocked:'Blocked',review:'Review',ready:'Setup checked'}[level]}
 cadStatus()
 let rows=[
 ['Geometry',d.objects.length+' shapes'+(d.construction?' · '+d.construction.operations.length+' operations':''),d.objects.length>0],
 ['Materials',d.objects.filter(o=>o.er>0).length+' dielectric shapes · '+d.z0+' Ω reference',!!report],
 ['Excitation',ports.length+' ports · drive '+d.active+(report?' · '+report.feeds.length+' gaps inspected':''),!!report&&!errors.length],
 ['Domain',(d.boundary==='closed'?'Closed box':'Open air')+(d.fields?' · record fields':''),!!report],
 ['Mesh',info?info.shape.join(' × ')+' · '+info.cells.toLocaleString()+' nodes'+(info.portCells?' · cells per gap '+info.portCells.join(', '):''):'Grid unavailable',!!info],
 ['Analysis',d.freq+' GHz · '+d.steps.toLocaleString()+' steps max · '+(d.threads||2)+' threads',!!report]
 ]
 const details=(d.cadStats||[]).map(v=>esc(v.id)+' · '+esc(v.measure)+' Δ '+Number(v.error).toFixed(2)+'%').join(' &nbsp; ')
 panel.innerHTML='<div class="cadSummary" data-level="'+level+'"><strong>'+checkedModel.text+'</strong> '+errors.length+' blockers · '+warnings.length+' notices</div><div id="cadMessages">'+errors.map(x=>'<p class="bad">'+esc(x)+'</p>').join('')+warnings.map(x=>'<p>'+esc(x)+'</p>').join('')+'</div><div id="gateList">'+rows.map(([name,detail,ok])=>'<div><b>'+(ok?'• ':'– ')+name+'</b><span>'+esc(detail)+'</span></div>').join('')+'</div>'+(details?'<p>CAD → solver &nbsp; '+details+'</p>':'')+'<p>Setup checks cover the submitted geometry and grid. Time decay, mesh convergence and RF targets require solver results.</p><div id="cadVerifyFoot"><button id="checkFeed">Inspect feed</button><button id="checkDomain">Domain</button><button id="seeGrid">Mesh</button><button id="commitSolve" class="primary" '+(errors.length?'disabled':'')+'>'+(warnings.length?'Run with notices':'Start simulation')+'</button></div>'
 if(report?.preview?.length){
  visualCheck(report,d)
  panel.querySelector('#gateList').after($('physical'))
 }
 if(info)meshInfo(info)
 click('checkFeed',()=>{
  $('modal').close()
  if(!ports.length){switchMode('manual');$('brushes').children[4].click();return}
  const m=errors.join(' ').match(/port\s*(\d+)/i)
  select(d.objects.indexOf(ports[Number(m?.[1]||d.active)-1]||ports[0]))
  $('props').scrollIntoView({block:'start'})
 })
 click('seeGrid',()=>{$('modal').close();$('mesh').click()})
 click('checkDomain',()=>{$('modal').close();$('domain').click()})
 click('commitSolve',async()=>{
  if(errors.length||running||stamp!==JSON.stringify(project))throw Error('Verify the current model again.')
  $('commitSolve').disabled=true
  const grid=await api('run',d)
  if(panel.isConnected)$('modal').close()
  running=true;meshInfo(grid);$('solve').textContent='Stop';await poll()
 })
}


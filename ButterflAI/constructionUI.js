// Shared construction tools. Render user text only through textContent or esc().
const cadInputs={expProfile:'axis elevation thickness swap startU startV endU endV tolerance closingU closingV ...',
 box:'x1 y1 z1 x2 y2 z2',slab:'x1 y1 z1 x2 y2 z2 εr tanδ',rod:'x1 y1 z1 x2 y2 z2 radius',wire:'radius X Y Z X Y Z …',polygon:'axis elevation thickness εr loss u1 v1 u2 v2 u3 v3 …',arc:'x y z radius start° sweep° rise radiusWire segments',port:'x1 y1 z1 x2 y2 z2',paired:'returnX returnY returnZ signalX signalY signalZ',sphere:'x y z radius',cone:'x y z baseRadius tipRadius height',array:'copies dx dy dz',mirror:'axis position',rotate:'axis degrees x y z',translate:'dx dy dz',union:'',cut:'',intersect:'',fillet:'radius',chamfer:'length'
}
const cadTools=Object.keys(cadInputs)
const cadCount=t=>['cut','intersect','union'].includes(t)?2:['translate','mirror','array','rotate','fillet','chamfer'].includes(t)?1:0
const cadLabel=t=>({slab:'Dielectric',rod:'Cylinder',cut:'Subtract',port:'Lumped port',paired:'Paired port',wire:'Wire path',polygon:'Profile',arc:'Arc / coil'}[t]||t[0].toUpperCase()+t.slice(1))
const cadDefault={expProfile:'2 0 1 0 0 1 30 9 0.01 30 12 0 12',box:'0 0 0 10 8 2',slab:'-15 -12 -1 15 12 0 3.55 0.0027',rod:'0 0 0 0 0 10 1',wire:'0.2 0 0 0 0 0 10',polygon:'2 0 0 0 0 0 0 8 0 5 6',arc:'0 0 0 5 0 180 0 0.2 24',port:'0 0 0 0 0 1',paired:'0 0 -1 0 0 0',sphere:'0 0 0 4',cone:'0 0 0 4 1 8',array:'2 15 0 0',mirror:'0 0',rotate:'2 90 0 0 0',translate:'10 0 0',fillet:'0.25',chamfer:'0.25'}
function cadFromScene(d){
 if(d.construction)return clone(d.construction)
 if(d.objects.length>96)throw Error('This converted model exceeds 96 operations. Edit the source body in the Solid workshop.')
 if(d.objects.some(o=>o.sigma||o.formulas||o.dcReturn!=null))throw Error('This scene contains conductivity, circuit intent or formulas. Retain those with Design variables or the Solid workshop.')
 return {name:d.name,assumptions:'Existing scene imported as editable numeric operations.',variables:[],operations:d.objects.map((o,i)=>{
  let tool=o.type,args
  if(tool==='wire')args=[o.r,...o.pts.flat()]
  else if(tool==='polygon')args=[o.normal??2,o.z,o.h||0,o.er||0,o.loss||0,...o.pts.flat()]
  else{args=[...o.a,...o.b]
   if(tool==='box'&&o.er){tool='slab';args.push(o.er,o.loss||0)}
   if(tool==='cylinder'){tool='rod';args.push(o.r)}
   if(tool==='port'&&o.symmetric)tool='paired'
  }
  return {id:'part'+(i+1),tool,refs:[],args:args.map(String)}
 })}
}
function cadLive(ops){
 const ids=new Set()
 for(const op of ops){if(['cut','union','intersect','fillet','chamfer'].includes(op.tool))op.refs.forEach(id=>ids.delete(id));ids.add(op.id)}
 return Array.from(ids)
}
function cadButton(text,fn,klass=''){
 const b=document.createElement('button');b.type='button';b.className=klass;b.textContent=text;b.onclick=fn;return b
}
function editConstruction(start='history',specific=null){
 if(running||tuning||portBatch||study?.active)throw Error('Finish the current solve first.')
 const original=clone(project),rev=revision
 let m=cadFromScene(original),pick=specific?m.operations.findIndex(o=>o.id===specific):m.operations.length-1
 modal('Construction studio', '<div id="construct"><div id="cadMeta"><label>Design name<input id="cadName" maxlength="128"></label><label>CAD pitch · mm<input type="number" min=".001" step="any" id="cadPitch"></label></div><div id="cadPages"><button id="historyTab">Operations</button><button id="variablesTab">Variables</button><button id="sourceTab">Source</button></div><div id="cadWork"></div><div id="cadNotice" role="status"></div><div id="cadFoot"><button id="cadLoad">Load recipe</button><button id="cadSave">Save recipe</button><button id="cadPreview">Check build</button><button class="primary" id="cadBuild">Rebuild model</button></div></div>')
 const pane=$('cadWork'),notice=$('cadNotice')
 $('cadName').value=m.name;$('cadName').oninput=e=>m.name=e.target.value
 $('cadPitch').value=original.cadPitch||.5
 let page='',busy=false
 function warn(e){notice.textContent=e?.message||String(e);notice.dataset.error='yes'}
 function syncSource(){
  if(page!=='source')return
  const x=JSON.parse($('cadSource').value)
  if(!x||!Array.isArray(x.variables)||!Array.isArray(x.operations)||x.operations.length>96||x.variables.length>48||!x.operations.every(o=>o&&cadTools.includes(o.tool)&&Array.isArray(o.args)&&Array.isArray(o.refs)&&typeof o.id==='string')||!x.variables.every(v=>v&&typeof v.id==='string'))throw Error('Use a construction recipe with variables and operations.')
  m=x;$('cadName').value=m.name;pick=pick<0?m.operations.length-1:Math.min(pick,m.operations.length-1)
 }
 function show(name){
  try{syncSource()}catch(e){warn(e);return}
  page=name;pane.innerHTML='';notice.textContent=''
  for(const id of ['history','variables','source'])$(id+'Tab').classList.toggle('on',page===id)
  if(page==='source'){
   pane.innerHTML='<label>Editable recipe · mm, degrees and ratios<textarea rows="14" id="cadSource" spellcheck="false"></textarea></label>'
   $('cadSource').value=JSON.stringify(m,null,2);return
  }
  if(page==='variables'){
   pane.innerHTML='<p>Use variable names in the operation fields. Set equal bounds to lock a value. Lock feed and substrate dimensions.</p><div class="cadVars"><b>Name</b><b>Value</b><b>Min</b><b>Max</b><b>Unit</b><b></b></div><div id="cadVarsList"></div><button id="newVariable">+ Variable</button>'
   m.variables.forEach((v,i)=>{
    const row=document.createElement('div');row.className='cadVars'
    for(const key of ['id','value','low','high','unit']){
     const input=document.createElement(key==='unit'?'select':'input')
     if(key==='unit')for(const u of ['mm','deg','ratio'])input.add(new Option(u,u))
     if(['value','low','high'].includes(key)){input.type='number';input.step='any'}
     input.setAttribute('aria-label',key+' '+(i+1));input.value=v[key];input.oninput=()=>{v[key]=input.type==='number'?input.valueAsNumber:input.value};row.append(input)
    }
    row.append(cadButton('×',()=>{m.variables.splice(i,1);show(page)}));$('cadVarsList').append(row)
   })
   $('newVariable').onclick=()=>{m.variables.push({id:'dim'+(m.variables.length+1),value:1,low:1,high:1,unit:'mm'});show(page)}
   return
  }
  pane.innerHTML='<div id="cadGrid"><div><div id="cadTimeline"></div><div class="row"><select id="toolMenu" aria-label="New operation"></select><button id="addStage">+ Add</button></div></div><div id="stageForm"></div></div>'
  for(const t of cadTools)$('toolMenu').add(new Option(cadLabel(t),t))
  const list=$('cadTimeline')
  m.operations.forEach((o,i)=>list.append(cadButton(String(i+1).padStart(2,'0')+'   '+o.id+'  ·  '+cadLabel(o.tool),()=>{pick=i;show('history')},pick===i?'on':'')))
  $('addStage').onclick=()=>{
   const tool=$('toolMenu').value,refs=cadLive(m.operations).slice(-cadCount(tool))
   if(cadCount(tool)>refs.length){warn('Create the operand bodies first.');return}
   let n=m.operations.length+1;while(m.operations.some(o=>o.id===tool+n))n++
   m.operations.push({id:tool+n,tool,refs:cadCount(tool)?refs:[],args:cadDefault[tool]?.split(' ')||[]})
   pick=m.operations.length-1;show('history')
  }
  const o=m.operations[pick],host=$('stageForm')
  if(!o){host.innerHTML='<h3>Start with a body or path</h3><p>Choose an operation on the left and click Add. All lengths are in millimeters.</p>';return}
  list.children[pick]?.scrollIntoView({block:'nearest'})
  host.innerHTML='<h3>'+esc(cadLabel(o.tool))+'</h3><label>Operation ID<input id="cadId" maxlength="31"></label><div id="cadRefs"></div><div id="cadArgs"></div><p id="cadHelp"></p><div class="row" id="cadStageActions"></div>'
  $('cadId').value=o.id;$('cadId').onchange=e=>{const id=e.target.value.trim()
   if(!/^[A-Za-z][A-Za-z0-9_]{0,30}$/.test(id)||m.operations.some(q=>q!==o&&q.id===id)){e.target.value=o.id;warn('Use a unique operation ID.');return}
   for(const q of m.operations)q.refs=q.refs.map(x=>x===o.id?id:x)
   o.id=id;show('history')
  }
  const live=cadLive(m.operations.slice(0,pick))
  for(let j=0;j<cadCount(o.tool);j++){
   const l=document.createElement('label'),s=document.createElement('select')
   l.textContent=j?'Tool body':'Target body';for(const id of live)s.add(new Option(id,id))
   s.value=o.refs[j];s.onchange=()=>o.refs[j]=s.value;l.append(s);$('cadRefs').append(l)
  }
  const labels=cadInputs[o.tool]
  if(labels.endsWith('…')){
   $('cadArgs').innerHTML='<label>'+esc(labels)+'<textarea id="cadPath" rows="6" spellcheck="false"></textarea></label>'
   $('cadPath').value=o.args.join(' ')
   $('cadPath').oninput=e=>o.args=e.target.value.trim().split(/[\s,]+/)
  }else if(labels)labels.split(' ').forEach((key,i)=>{
   const l=document.createElement('label'),a=document.createElement('input')
   l.textContent=key;a.value=o.args[i]??'';a.oninput=()=>o.args[i]=a.value.trim();l.append(a);$('cadArgs').append(l)
  })
  $('cadHelp').textContent=({cut:'Subtract the tool from the target. Both inputs are consumed.',wire:'Radius followed by XYZ coordinates. Use one expression per coordinate.',paired:'Return to center signal. Second return mirrors the first.',port:'Connect two metal points along one axis across a free gap.',polygon:'Axis 0 = YZ, 1 = ZX, 2 = XY. Thickness zero makes a sheet.',mirror:'Copy across a plane. Axis 0 = X, 1 = Y, 2 = Z.'}[o.tool]||'Use numbers or variables with + − × ÷, typed as + - * /. Axis 0 = X, 1 = Y, 2 = Z.')
  for(const dir of [-1,1])$('cadStageActions').append(cadButton(dir<0?'Move up':'Move down',()=>{if(!m.operations[pick+dir])return;m.operations.splice(pick,1);m.operations.splice(pick+=dir,0,o);show('history')}))
  $('cadStageActions').append(cadButton('Remove',()=>{if(m.operations.some(q=>q.refs.includes(o.id))){warn('Remove dependent operations first.');return}m.operations.splice(pick,1);pick=Math.max(0,pick-1);show('history')}))
 }
 for(const id of ['history','variables','source'])$(id+'Tab').onclick=()=>show(id)
 $('cadSave').onclick=()=>{try{syncSource();save('Construction.json',JSON.stringify(m,null,2))}catch(e){warn(e)}}
 $('cadLoad').onclick=()=>load(obj=>{show('source');if(!$('cadSource'))return;$('cadSource').value=JSON.stringify(obj.construction||obj,null,2);pick=0;show('history')})
 async function buildModel(apply){
  if(busy)return
  try{
   syncSource();busy=true;notice.dataset.error='';notice.textContent='Rebuilding and checking geometry…'
   const source=JSON.stringify(m),pitch=val('cadPitch')
   const r=await api('construction',{model:m,settings:{...original,objects:undefined,construction:undefined,cadPitch:pitch}})
   syncSource()
   if(!notice.isConnected||!$('modal').open)return
   if(rev!==revision||JSON.stringify(m)!==source||pitch!==val('cadPitch'))throw Error('Model or inputs changed. Check again.')
   validate(r.project)
   const text=r.trace.length+' operations · '+r.project.objects.length+' output shapes · '+r.grid.toLocaleString()+' grid nodes. '+r.stats.map(v=>v.id+' '+v.measure+' Δ '+v.error.toFixed(2)+'%').join(' ')
   if(apply){$('modal').close();set(r.project,0,true,false);notify(text);return}
   notice.textContent=text+' '+r.warnings.join(' ')
  }catch(e){warn(e)}finally{busy=false}
 }
 $('cadBuild').onclick=()=>buildModel(true);$('cadPreview').onclick=()=>buildModel(false)
 show(start)
}
window.editConstruction=editConstruction


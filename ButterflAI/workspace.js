// Interactive grid, geometric sketches, solver controls and modal studies.
const lattice=new T.Group();scene.add(lattice)
let latticeToken=0
function clearMesh(){
 if(guides)guides.visible=gridOn
 latticeToken++;dispose(lattice);$('meshToggle').classList.remove('on');$('meshRead').textContent=''
}
for(const [id,v] of [['lookX','right'],['lookY','front'],['lookZ','top']])click(id,()=>fit(v))
$('planeAxis').onchange=()=>{abort();fit(['top','front','right'][$('planeAxis').selectedIndex])}
function reportLive(s){
 const text=s.log||'',found=[...text.matchAll(/Timestep:\s*(\d+).*?Energy:.*?\(([^)]+)\)/g)].at(-1)
 $('waveTrace').hidden=!running||!s.trace?.length
 if(running&&s.trace?.length){
  const ctx=$('waveTrace').getContext('2d'),t=s.trace,scale=Math.max(1e-20,...t.map(Math.abs))
  ctx.clearRect(0,0,500,120);ctx.beginPath();ctx.strokeStyle='#8ce4d4';ctx.lineWidth=2
  t.forEach((v,i)=>ctx.lineTo(i*499/t.length,60-53*v/scale));ctx.stroke()
 }
 $('runtime').hidden=!running
 $('runtime').firstElementChild.style.width=(found?Math.min(100,100*Number(found[1])/s.limit):0)+'%'
 $('live').textContent=!running?'':found?Number(found[1]).toLocaleString()+' steps · '+found[2]:'Initializing grid and source…'
}
async function displayGrid(){
 if(lattice.children.length){clearMesh();draw();return}
 const key=++latticeToken
 const {xml,info}=await api('mesh',project)
 if(key!==latticeToken)return
 meshInfo(info)
 const doc=new DOMParser().parseFromString(xml,'application/xml')
 const grids=[...'XYZ'].map(x=>doc.querySelector(x+'Lines').textContent.split(',').map(Number))
 const size=extent*.64
 for(let k=0;k<3;k++){
   const vertices=[],i=(k+1)%3,j=(k+2)%3,mid=center.toArray()
   const nearest=(g,x)=>g.reduce((a,b)=>Math.abs(b-x)<Math.abs(a-x)?b:a)
   const ranges=grids.map((g,n)=>[nearest(g,mid[n]-size),nearest(g,mid[n]+size)])
   const p=[...mid];p[k]=ranges[k][0]
   for(const [m,n] of [[i,j],[j,i]]){
    for(const v of grids[m]){
     if(v<ranges[m][0]||v>ranges[m][1])continue
     p[m]=v;p[n]=ranges[n][0];vertices.push(...p);p[n]=ranges[n][1];vertices.push(...p)
    }
   }
   const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(vertices,3))
   lattice.add(new T.LineSegments(geo,new T.LineBasicMaterial({color:[0x69b8ff,0x9697ff,0x47e2d6][k],transparent:true,opacity:.42,depthWrite:false})))
 }
 $('meshToggle').classList.add('on')
 $('meshRead').textContent='GRID SECTIONS   /   '+info.shape.join(' × ')+'   /   '+info.cells.toLocaleString()+' nodes'
 guides.visible=false;draw()
}
click('meshToggle',async()=>{await displayGrid();if(!lattice.children.length){guides.visible=gridOn;draw()}})
const extra=document.createElement('div')
extra.id='opsBar';extra.innerHTML='<button id="create">+ Draw by XYZ</button><button id="motion">Transform</button><button id="guide">Modes & lines</button><button id="meshPrefs">Mesh settings</button>'
$('catalogTools').before(extra)
click('meshPrefs',()=>{
 const zone=project.zones?.[0]
 modal('Grid & convergence',`<div class="pair"><label>Mesh policy<select id="meshType"><option value="baseline">Standard Yee grid</option><option value="local">Local feed and cylinder refinement</option><option value="focus">Focus near wires and curves</option><option value="precision">Fine wire study · 60, 70, 80</option></select></label><label>Maximum passes<input id="passCount" type="number" min="3" max="5" value="${+project.passes||3}"></label></div>
 <label>Maximum change in complex S<input type="number" id="ds" value="${+project.deltaS||.02}" step=".005"></label>
 <p>Compare every frequency and receiver in the driven column. Also require less than 0.5% shift in the sampled minimum, 0.5 dB center and depth changes, and 1 dB change across the sweep. The run stops on a warning.</p>
 <label id="proto"><input type="checkbox" id="useZone" ${zone?'checked':''}>Local spacing constraint · XYZ in mm</label>
 <div class="pair"><label>Lower corner<input id="lo" value="${esc((zone?.a||[-5,-5,-5]).join(', '))}"></label><label>Upper corner<input id="hi" value="${esc((zone?.b||[5,5,5]).join(', '))}"></label></div>
 <label>Maximum cell inside region · mm<input id="pitch" type="number" value="${+zone?.mm||1}"></label>
 <p>Rectilinear grid lines extend across the domain. Tight spacing can increase memory and time sharply.</p><button id="applyMesh" class="primary wide">Apply grid settings</button>`)
 $('meshType').value=project.wireStudy?'precision':project.meshPolicy||'baseline'
 click('applyMesh',async()=>{
  const d=clone(project);d.meshPolicy=$('meshType').value;d.passes=val('passCount');d.deltaS=val('ds')
  if(!Number.isInteger(d.passes)||d.passes<3||d.passes>5||d.deltaS<=0||d.deltaS>.02)throw Error('Choose 3–5 passes and 0 < ΔS ≤ 0.02')
  if(d.meshPolicy==='precision'){d.meshPolicy='focus';d.wireStudy=true;d.steps=Math.max(30000,d.steps);d.passes=3;d.res=60}else delete d.wireStudy
  d.zones=[$('useZone').checked?{a:triple($('lo').value),b:triple($('hi').value),mm:val('pitch')}:null,...(d.zones||[]).slice(1)].filter(Boolean)
  if(d.objects.some(o=>o.type==='port'))meshInfo((await api('mesh',d)).info)
  set(d,selected,false);$('refine').textContent='Refine ×'+d.passes;$('modal').close()
 })
})
function triple(s){const a=s.trim().split(/[,\s]+/).map(Number);if(a.length!==3||!a.every(Number.isFinite))throw Error('Use three numeric coordinates per line');return a}
click('create',()=>{
 modal('Draw by coordinates',`<div class="pair"><label>Primitive<select id="primitive"><option value="wire">Wire path</option><option value="box">Box / sheet</option><option value="port">Lumped port</option><option value="cylinder">Cylinder</option><option value="polygon">Polygon · XY</option><option value="arc">Circular arc · XY</option></select></label><label>Name<input id="partName" placeholder="Automatic"></label></div>
 <label id="ptLabel">Vertices · X Y Z per line in mm</label><textarea id="coords" rows="5" style="font:14px/1.65 Consolas,monospace">-32 0 0
-1 0 0</textarea>
 <div class="triple"><label>Radius<input type="number" id="radius" value="0.6"></label><label>εr · 0 PEC<input type="number" id="eps" value="0"></label><label>Extrude<input id="extr" value="0" type="number"></label></div>
 <div id="arcBox" class="triple" hidden><label>Arc radius<input id="bend" type="number" value="20"></label><label>Start °<input id="alpha" value="0" type="number"></label><label>End °<input id="omega" value="270" type="number"></label></div>
 <p id="problem"></p><div class="pair"><button id="addMore">Add &amp; continue</button><button class="primary" id="addOne">Add to model</button></div>`)
 $('primitive').onchange=()=>{let t=$('primitive').value;$('arcBox').hidden=t!=='arc';$('ptLabel').textContent=t==='arc'?'Center · X Y Z':t==='polygon'?'Coplanar vertices · X Y Z per line':t==='wire'?'Vertices · X Y Z per line':'Start and end · X Y Z per line'}
 for(const id of ['addMore','addOne'])click(id,()=>{
  try{
   const type=$('primitive').value,pts=$('coords').value.trim().split(/\n/).map(triple)
   const d=clone(project),o={name:$('partName').value||type+' '+(project.objects.length+1),type,er:val('eps')}
   if(type==='wire'||type==='arc'){
    o.r=val('radius');o.er=0;o.type='wire';o.pts=pts
    if(type==='arc'){
     if(pts.length!==1||val('bend')<=0||val('alpha')===val('omega'))throw Error('Give one center, a positive radius and distinct angles')
     const [x,y,z]=pts[0];o.pts=Array.from({length:65},(_,i)=>{const a=(val('alpha')+(val('omega')-val('alpha'))*i/64)*Math.PI/180;return [x+val('bend')*Math.cos(a),y+val('bend')*Math.sin(a),z]})
    }
   }else if(type==='polygon'){
    if(pts.some(v=>v[2]!==pts[0][2]))throw Error('All polygon vertices must have the same Z')
    o.z=pts[0][2];o.h=val('extr');o.pts=pts.map(a=>a.slice(0,2))
   }else{
    if(pts.length!==2)throw Error('Enter two XYZ rows')
    o.a=pts[0];o.b=pts[1];if(type==='cylinder')o.r=val('radius');if(type==='port')o.er=0
   }
   d.objects.push(o);delete d.recipe
   set(d,d.objects.length-1)
   if(id==='addOne')$('modal').close()
   else{$('partName').value='';$('problem').textContent='Added '+o.name+' · '+d.objects.length+' parts';$('coords').select()}
  }catch(e){$('problem').textContent=e.message}
 })
})
click('motion',()=>{
 const part=project.objects[selected];if(!part)throw Error('Select geometry first.')
 modal('Transform geometry',`<label>Scope<select id="scope"><option>Selected part</option><option>Entire model</option></select></label><label>Translate XYZ · mm<input id="shift" value="0, 0, 0"></label><label>Rotation origin XYZ<input id="pivot" value="0, 0, 0"></label><div class="pair"><label>Rotation axis<select id="rotaxis"><option>Z</option><option>X</option><option>Y</option></select></label><label>Angle °<input id="angle" type="number" value="0"></label></div><label>Radial array · total instances<input id="instances" type="number" min="1" max="32" value="1"></label><p>Boxes and ports support quarter turns. XY polygons rotate about Z. Arrays keep the original as instance one.</p><button class="primary wide" id="goTransform">Apply transform</button>`)
 click('goTransform',()=>{
  const pivot=vec(triple($('pivot').value)),axis=vec([[0,0,1],[1,0,0],[0,1,0]][$('rotaxis').selectedIndex]),offset=vec(triple($('shift').value))
  const n=val('instances'),a=val('angle'),d=clone(project),all=$('scope').selectedIndex
  if(!Number.isInteger(n)||n<1||n>32||n>1&&!a&&!offset.length())throw Error('Use 1–32 instances with distinct positions')
  function transform(o,k){
   const f=p=>vec(p).sub(pivot).applyAxisAngle(axis,a*k*Math.PI/180).add(pivot).addScaledVector(offset,k).toArray().map(x=>+x.toFixed(7))
   if(o.type==='polygon'){
    if(a&&axis.z!==1)throw Error('Polygons require Z rotation')
    o.pts=o.pts.map(p=>f([...p,o.z]).slice(0,2));o.z+=k*offset.z
   }else if(o.pts)o.pts=o.pts.map(f)
   else{if(['box','port'].includes(o.type)&&a%90)throw Error('Rotate axis-aligned parts by multiples of 90°');o.a=f(o.a);o.b=f(o.b)}
   return o
  }
  if(n===1)d.objects=d.objects.map((o,i)=>all||i===selected?transform(o,1):o)
  else for(let k=1;k<n;k++)for(const o of all?project.objects:[part])d.objects.push(transform(clone(o),k))
  delete d.recipe;set(d,selected);$('modal').close()
 })
})

panel.insertAdjacentHTML('beforeend','<button class="wide" id="findDesign">Search designs by target</button>')
click('findDesign',()=>{
 modal('Match designs from local solves',`<div class="pair"><label>Low · GHz<input id="goalMin" type="number" value="${(project.freq*.97).toFixed(5)}"></label><label>High · GHz<input id="goalMax" type="number" value="${(project.freq*1.03).toFixed(5)}"></label><label>Max reflection · dB<input type="number" id="goalMatch" value="-10"></label><label>Longest side ≤ mm<input type="number" id="maxSide" value="500"></label></div><label>Minimum realized gain at run center in band · optional dBi<input id="minGain" type="number"></label><button class="primary wide" id="searchRuns">Rank local runs</button><p>Screening only. Uses worst sampled driven reflection, including both neighboring band limits. Excludes warnings and closed cavities. Recheck any candidate on finer grids.</p><div id="rankList"></div>`)
 click('searchRuns',async()=>{
  const matches=await api('rank',{lo:val('goalMin'),hi:val('goalMax'),maxDim:val('maxSide'),match:val('goalMatch'),gain:$('minGain').value?val('minGain'):null})
  $('rankList').innerHTML=matches.map((m,i)=>'<button id="match'+i+'" class="wide">'+esc(m.name)+' · '+m.mm.toFixed(1)+' mm · '+m.res+' c/λ · '+m.db.toFixed(2)+' dB · '+(m.passes?'in target':'outside')+'</button>').join('')||'<p>No eligible runs. Expand the limits or simulate more designs.</p>'
  matches.forEach((m,i)=>click('match'+i,async()=>{result=checkResult(await api('recall',{id:m.id}));set(result.project);plot();$('modal').close()}))
 })
})
$('title').style.pointerEvents='auto';$('title').style.cursor='pointer';$('title').title='Rename project'
click('title',()=>{modal('Project name','<label>Name<input id="displayName"></label><button class="wide primary" id="rename">Rename</button>');$('displayName').value=project.name;click('rename',()=>{const d=clone(project);d.name=$('displayName').value.trim().slice(0,120)||'Untitled';set(d,selected,false);$('modal').close()})})
let portBatch=null
panel.insertAdjacentHTML('beforeend','<button class="wide" id="matrix">Full S-matrix · Touchstone</button>')
click('matrix',()=>{
 const n=project.objects.filter(o=>o.type==='port').length
 if(running||portBatch||tuning||study?.active)throw Error('Wait for other solves to finish')
 if(n<2)throw Error('Add at least two ports. Use S1P in the results panel for one port.')
 modal('All drive ports','<p>Run '+n+' sequential openEMS simulations. Each receiver is terminated at '+Number(project.z0)+' Ω. Radiation capture is off for this network sweep. Any solver warning stops the batch.</p><button id="startMatrix" class="wide primary">Solve '+n+' columns</button>')
 click('startMatrix',async()=>{$('modal').close();portBatch={d:clone(project),n,cols:[],rev:revision};await matrixNext()})
})
async function matrixNext(run){
 const t=portBatch
 if(!t)return
 try{
  if(t.rev!==revision)throw Error('Design changed. Restart network sweep.')
  if(run){
   if(run.warnings.length)throw Error('Matrix stopped. Inspect the solver warnings.')
   if(run.project.active!==t.cols.length+1)throw Error('Unexpected drive. Check concurrent sessions.')
   t.cols.push(run)
  }
  if(t.cols.length<t.n){
   const d={...t.d,active:t.cols.length+1,fields:false}
   $('tuneLog').textContent='Driving port '+d.active+' of '+t.n
   meshInfo(await api('run',d));running=true;await poll();return
  }
  let err=0;const lines=['! ButterflAI openEMS | '+t.cols.map(c=>c.folder).join(' '),'# GHz S RI R '+t.d.z0]
  for(let k=0;k<101;k++){
   let m=t.cols.map(c=>c.rows[k].slice(3))
   for(let i=0;i<t.n;i++)for(let j=0;j<i;j++)err=Math.max(err,Math.hypot(m[i][j][0]-m[j][i][0],m[i][j][1]-m[j][i][1]))
   const data=t.n===2?[m.flat()]:m.map((_,i)=>m.map(c=>c[i]))
   let first=true
   for(const row of data)for(let i=0;i<row.length;i+=4){
    lines.push((first?t.cols[0].rows[k][0]+' ':' ')+row.slice(i,i+4).flatMap(q=>q.slice(0,2)).join(' '));first=false
   }
  }
  $('tuneLog').textContent='Completed '+t.n+' drive columns'
  modal('Full S-matrix','<p>'+t.n+' ports · 101 frequencies · max |Sij − Sji| = '+err.toPrecision(4)+'</p><p>Reciprocity alone does not establish mesh convergence.</p><button id="networkSave" class="wide primary">Export .s'+t.n+'p</button>')
  $('body').insertAdjacentHTML('beforeend','<button class="wide" id="allTraces">Plot every S-parameter · VSWR · CSV</button>')
  for(const c of t.cols)networkIndex.set(c,t.cols)
  $('body').insertAdjacentHTML('beforeend','<button class="wide" id="archiveNetwork">Save full network with model</button>')
  click('archiveNetwork',()=>save('network.json',JSON.stringify({kind:'ButterflAI-network-v1',columns:t.cols})))
  click('allTraces',()=>{result=t.cols[t.cols.length-1];reports(t.cols)})
  click('networkSave',()=>save('ButterflAI.s'+t.n+'p',lines.join('\n')+'\n'));portBatch=null
 }catch(e){running=false;portBatch=null;$('tuneLog').textContent=e.message}
}
$('example').insertAdjacentHTML('beforebegin','<button class="wide" id="showcase">Verified study files</button>')
click('showcase',()=>{
 modal('Saved mesh studies','<p>Open a saved numerical study in this workspace. Save your current project first. These are simulations only.</p><button class="wide" id="loadWing">Splitwing · refined · 74 cells / λ</button><button class="wide" id="loadFirst">Splitwing · initial · unconverged</button><button class="wide" id="loadWire">144 mm dipole · 80 cells / λ</button>')
 for(const [id,design] of [['loadWing','Splitwing-refined'],['loadFirst','Splitwing-original'],['loadWire','Wire-check']]){
  click(id,async()=>{if(running)throw Error('Wait for the current solver');result=checkResult(await api('showcase',{design}));set(result.project);meshInfo(result.info);plot();$('modal').close();$('job').textContent='Saved study · '+result.folder})
 }
})

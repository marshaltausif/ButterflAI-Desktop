import './optimizer.js';
import * as T from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import {STLExporter} from 'three/examples/jsm/exporters/STLExporter.js';
const $=k=>document.getElementById(k), val=k=>+$(k).value,vec=p=>new T.Vector3(...p),clone=structuredClone;
const esc=t=>String(t).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
let msgTimer;
function notify(t){$('notice').textContent=t;$('notice').hidden=false;clearTimeout(msgTimer);msgTimer=setTimeout(()=>$('notice').hidden=true,6500)}
function click(id,fn){$(id).onclick=async()=>{try{await fn()}catch(e){if($('modal').open)$('modal').close();notify(e.message)}}}
function modal(t,html){$('heading').textContent=t;$('body').innerHTML=html;if(!$('modal').open)$('modal').showModal()}
click('close',()=>$('modal').close());
const host=$('view'),scene=new T.Scene(),camera=new T.OrthographicCamera(-1,1,1,-1,.001,1e7);
camera.up.set(0,0,1);
const renderer=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(2,devicePixelRatio));host.prepend(renderer.domElement);
const canvas=renderer.domElement,orbit=new OrbitControls(camera,canvas);
orbit.screenSpacePanning=true;
const group=new T.Group(),ghost=new T.Group();
scene.add(group,ghost,new T.HemisphereLight(0xe9f5ff,0x8795a4,1.75));
const sun=new T.DirectionalLight(0xfff4de,2.25);sun.position.set(3,-4,8);scene.add(sun);
const side=new T.DirectionalLight(0x9cd3ff,1.6);side.position.set(-4,2,1);scene.add(side);
let project=model(17,2.45),selected=0,history=[],future=[],guides,gridOn=true,edges=true,extent=1,scale=1,center=new T.Vector3(),items=[],clip=null,brush='',path=[],result=null,running=false,mode='general',revision=0;
const online=location.protocol==='http:',draw=()=>renderer.render(scene,camera);
orbit.addEventListener('change',draw);
function resize(){
 const w=host.clientWidth,h=host.clientHeight;if(!w||!h)return;
 renderer.setSize(w,h,false);camera.left=-scale*w/h;camera.right=-camera.left;camera.top=scale;camera.bottom=-scale;camera.updateProjectionMatrix();draw()
}
new ResizeObserver(resize).observe(host);
function fit(view='iso'){
 const aim=view==='right'?[1,0,.00001]:view==='top'?[0,-.00001,1]:view==='front'?[0,-1,.00001]:view==='fit'?camera.position.clone().sub(orbit.target).normalize().toArray():[.68,-1.04,.95];
 camera.position.copy(center).addScaledVector(vec(aim),extent*4);orbit.target.copy(center);camera.near=extent*.0001;camera.far=extent*1000;camera.zoom=1;
 camera.lookAt(center);camera.updateMatrixWorld(true)
 const bbox=new T.Box3().setFromObject(group)
 const screenBox=bbox.clone().applyMatrix4(camera.matrixWorldInverse)
 const spans=screenBox.getSize(new T.Vector3())
 scale=Math.max(extent*.58,spans.y*.66,spans.x*.62*host.clientHeight/Math.max(1,host.clientWidth));
 orbit.update();resize()
}
function dispose(g){g.traverse(c=>{c.geometry?.dispose();c.material?.dispose()});g.clear()}
function color(o){return o.type==='port'?'#ff527a':o.er?'#159781':'#efa54a'}
function pipe(a,b,r,mat){
 const u=vec(a),v=vec(b),dir=v.clone().sub(u);
 const m=new T.Mesh(new T.CylinderGeometry(r,r,dir.length(),20),mat);
 m.position.copy(u).lerp(v,.5);m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),dir.normalize());return m
}
function object3D(o,i,frequency=project.freq){
 const group=new T.Group(),port=o.type==='port',base=color(o);
 const mat=new T.MeshStandardMaterial({color:base,roughness:.45,metalness:o.er?.08:.28,side:T.DoubleSide,transparent:!!o.er,opacity:o.er?.68:1,depthWrite:!o.er,polygonOffset:true,polygonOffsetFactor:0,polygonOffsetUnits:o.er?1:port?-2:-1,emissive:port?0xff2244:0,emissiveIntensity:.45});
 const lineMat=new T.LineBasicMaterial({color:i===selected?0xfcffff:o.er?0x51cebb:0xffcb83,transparent:true,opacity:i===selected?.98:.65});
 function add(m){
   m.userData.index=i;m.renderOrder=i;group.add(m);
   const outline=new T.LineSegments(new T.EdgesGeometry(m.geometry,28),lineMat);outline.visible=edges;m.add(outline)
 }
 if(o.type==='box'){
  const u=vec(o.a),v=vec(o.b),size=v.clone().sub(u).toArray().map(a=>Math.abs(a));
  const m=new T.Mesh(new T.BoxGeometry(...size),mat);m.position.copy(u).lerp(v,.5);add(m)
 }else if(o.type==='polygon'){
  const s=new T.Shape(o.pts.map(q=>new T.Vector2(...q)));
  let m=new T.Mesh(o.h?new T.ExtrudeGeometry(s,{depth:o.h,bevelEnabled:false}):new T.ShapeGeometry(s),mat);const axis=o.normal??2
  if(axis!==2)m.quaternion.setFromAxisAngle(new T.Vector3(1,1,1).normalize(),axis===0?2*Math.PI/3:-2*Math.PI/3)
  m.position.setComponent(axis,o.z);add(m)
 }else if(o.type==='wire'){
  for(let j=1;j<o.pts.length;j++)add(pipe(o.pts[j-1],o.pts[j],o.r,mat))
 }else {
  const radius=port?Math.max(.00001,299.792458/frequency*.003):o.r
  add(pipe(o.a,o.b,radius,mat))
  if(port&&o.symmetric)add(pipe(o.b,o.b.map((x,j)=>2*x-o.a[j]),radius,mat))
 }
 return group
}
function validate(d){
 const num=x=>Number.isFinite(x)&&Math.abs(x)<=1e6,pt=(x,n)=>Array.isArray(x)&&x.length===n&&x.every(num);
 if(!Array.isArray(d.objects)||d.objects.length>1200||typeof d.name!=='string'||!['freq','span','z0','active','res','steps'].every(k=>num(d[k]))||d.freq<.01||d.freq>300||d.span<.1||d.span>.85||!Number.isInteger(d.active))throw Error('Check project settings. Span must be 10–85%.');
 let vertices=0;
 for(const o of d.objects){
   if(!['wire','polygon','box','port','cylinder'].includes(o.type)||typeof o.name!=='string'||!num(o.er)||o.er<0||(o.er>0&&o.er<1)||!num(o.loss??0))throw Error('Invalid object or material');
   if(o.type==='wire'||o.type==='polygon'){
    const poly=o.type==='polygon';
    if(!Array.isArray(o.pts)||o.pts.length<(poly?3:2)||o.pts.length>2048||o.pts.some(t=>!pt(t,poly?2:3))||(poly&&(!num(o.z)||!num(o.h)||o.h<0)))throw Error('Invalid vertex list or extrusion');
    vertices+=o.pts.length;
   }else if(!pt(o.a,3)||!pt(o.b,3)||o.a.every((x,j)=>x===o.b[j]))throw Error('Define two distinct XYZ endpoints');
   if(['wire','cylinder'].includes(o.type)&&(!num(o.r)||o.r<=0))throw Error('Radius must be positive');
   if(o.type==='port'&&o.a.filter((x,j)=>x!==o.b[j]).length!==1)throw Error('Ports must run along one axis')
 }
 if(vertices>10000)throw Error('Reduce total path vertices to 10,000')
}
function rebuild(reset=true){
 if($('refine'))$('refine').textContent='Refine ×'+(project.passes||3)
 clearMesh()
 if($('levels')&&study&&!study.active&&JSON.stringify(study.d)!==JSON.stringify(project))$('levels').textContent=''
 if($('summary'))$('summary').textContent=(project.boundary==='closed'?'PEC enclosure':'Open air · PML 8')+(project.fields?' · fields on':'')
 stopReplay();dispose(group);items=project.objects.map((o,i)=>object3D(o,i));items.forEach(m=>group.add(m));
 const box=new T.Box3().setFromObject(group);
 center=box.getCenter(new T.Vector3());extent=box.isEmpty()?100:Math.max(.1,...box.getSize(new T.Vector3()).toArray());
 if(guides){scene.remove(guides);guides.geometry.dispose();guides.material.dispose()}
 const step=10**Math.floor(Math.log10(extent/6));
 guides=new T.GridHelper(step*160,160,0x48788a,0x344e60);guides.rotateX(Math.PI/2);guides.material.transparent=true;guides.material.opacity=.42;guides.position.z=(box.isEmpty()?0:box.min.z)-extent*.006;guides.visible=gridOn;scene.add(guides);
 if(reset)fit();draw();
 $('title').innerHTML=esc(project.name)+'<small>'+project.freq+' GHz · '+items.length+' objects · '+project.objects.filter(o=>o.type==='port').length+' port'+(project.objects.filter(o=>o.type==='port').length===1?'':'s')+'</small>';
 $('status').textContent='Drag to orbit   /   Right drag to pan   /   Wheel to zoom';
 $('back').disabled=!history.length;$('next').disabled=!future.length;
 for(const k of ['res','steps','z0','active'])$(k).value=project[k];
 $('span').value=+(project.span*100).toFixed(6);$('center').value=project.freq;
 $('parts').textContent=items.length;
 $('list').innerHTML=project.objects.map((o,i)=>'<button class="item '+(selected===i?'sel':'')+'" id="part'+i+'"><i style="background:'+color(o)+'"></i><span>'+esc(o.name)+'</span><code>'+o.type+'</code></button>').join('');
 items.forEach((_,i)=>click('part'+i,()=>select(i)));properties();window.cadRefresh?.()
}
function select(i){stopReplay();selected=i;rebuild(false);$('part'+i)?.scrollIntoView({block:'nearest'})}
function set(d,index=0,reset=true,animate=false){
 validate(d)
 if(d.construction&&project.construction&&d.constructionHash===project.constructionHash&&JSON.stringify(d.objects)!==JSON.stringify(project.objects)){
  if(!confirm('This edit changes the generated geometry. Detach the operation history and edit a static copy? Undo restores the linked model.'))return
  delete d.construction;delete d.constructionHash;delete d.constructionVersion;delete d.cadStats;delete d.designSpec
 }
 history.push(project);if(history.length>45)history.shift();future.length=0;abort();project=d;selected=index;revision++;rebuild(reset);if(animate)replay();stale()
}
function stale(){window.studioEdited?.();syncDeck();if(!running)$('job').textContent='';if(result)plot()}
for(const [id,from,to] of [['back',history,future],['next',future,history]])click(id,()=>{if(!from.length)return;abort();to.push(project);project=from.pop();selected=0;revision++;rebuild();stale()});
function properties(){
 const o=project.objects[selected];
 if(!o){$('props').textContent='Select a part or draw a new one.';return}
 const field=(key,label,v)=>'<label>'+label+'<input id="v'+key+'" value="'+esc(v)+'"></label>';
 $('props').innerHTML=field('name','Part name',o.name)+(o.pts?'<label>Vertices · '+(o.type==='wire'?'XYZ':'XY')+' per line<textarea id="vpts" rows="4">'+o.pts.map(p=>p.join(', ')).join('\n')+'</textarea></label>':field('a','Start · X, Y, Z',o.a.join(', '))+field('b','End · X, Y, Z',o.b.join(', ')))+(o.r?field('r','Radius',o.r):'')+(o.type==='polygon'?'<div class="pair">'+field('z','Z',o.z)+field('h','Height',o.h)+'</div>':'')+(!['port','wire'].includes(o.type)?'<div class="pair">'+field('er','εᵣ · 0 PEC',o.er)+field('loss','Loss tan δ',o.loss||0)+'</div>'+field('sigma','Bulk conductivity · S/m (0 = default)',o.sigma||0):'')+'<button class="wide primary" id="apply">Apply changes</button><div class="row wide"><button id="duplicate">Copy + move</button><button id="remove">Delete</button></div>';
 click('apply',()=>{if(o.formulas)throw Error('Edit linked parts through Design variables or detach the formulas first.')

   const d=clone(project),q=d.objects[selected],coords=t=>t.trim().split(/[,\s]+/).map(Number);
   q.name=$('vname').value;for(const k of ['z','h','r','er','loss','sigma'])if($('v'+k))q[k]=val('v'+k);
   if(q.pts)q.pts=$('vpts').value.trim().split('\n').map(coords);else{q.a=coords($('va').value);q.b=coords($('vb').value)}
   set(d,selected,false)
 });
 click('duplicate',()=>{const off=window.prompt('Offset X, Y, Z in mm','10, 0, 0');if(!off)return;
 const shift=off.split(',').map(Number),q=clone(o),d=clone(project);
 if(shift.length!==3||!shift.every(Number.isFinite))throw Error('Enter three coordinates');
 move(q,(x,k)=>x+shift[k]);q.name+=' copy';d.objects.push(q);set(d,d.objects.length-1)});
 click('remove',()=>{const d=clone(project);d.objects.splice(selected,1);set(d,Math.max(0,selected-1),false)})
}
function move(o,fn){if(o.type==='polygon'&&o.normal!=null&&o.normal!==2){o.pts=o.pts.map(t=>t.map((v,i)=>fn(v,(o.normal+1+i)%3)));o.z=fn(o.z,o.normal);return}if(o.pts){o.pts=o.pts.map(t=>t.map(fn));if(o.type==='polygon')o.z=fn(o.z,2)}else{o.a=o.a.map(fn);o.b=o.b.map(fn)}}
function scaled(factor){
 if(!Number.isFinite(factor)||factor<=0)throw Error('Enter a positive linear scale');
 const d=clone(project);for(const o of d.objects){move(o,x=>+(x*factor).toFixed(7));if(o.r)o.r*=factor;if(o.h)o.h*=factor}set(d,0,true,true)
}
click('scaleModel',()=>{const f=window.prompt('Linear scale factor, including substrate and port geometry','1.05');if(f)scaled(+f)});
for(const v of ['iso','top','front','fit'])click(v,()=>fit(v));
click('grid',()=>{guides.visible=gridOn=!gridOn;draw()});click('outline',()=>{edges=!edges;rebuild(false)});
function stopReplay(){
 if(clip){
  cancelAnimationFrame(clip.frame)
  clip.reset?.()
 }
 clip=null;items.forEach(m=>m.visible=true);if(!brush)dispose(ghost)
 $('pointer').hidden=$('pause').hidden=true;$('replay').textContent='▷ Replay build';$('tip').textContent='';draw()
}
function replay(changed=null){
 if(!items.length)return
 stopReplay();abort()
 const names=new Map(),ops=project.construction?.operations||[]
 project.objects.forEach((o,i)=>{
   const id=o.operationId||'body'+i
   if(!names.has(id))names.set(id,[])
   names.get(id).push(i)
 })
 const order=new Map(ops.map((o,i)=>[o.id,i]))
 const rows=[...names].filter(([id])=>!changed||changed.has(id)).sort(([a],[b])=>(order.get(a)??1e6)-(order.get(b)??1e6))
 if(!rows.length)return
 const cursor=$('pointer'),tag=cursor.querySelector('b'),tip=$('tip')
 const buttons=Array.from(document.querySelectorAll('#cadFeatures button'))
 const line=new T.Line(new T.BufferGeometry(),new T.LineBasicMaterial({color:0x60ffdc,depthTest:false,depthWrite:false,transparent:true}))
 line.renderOrder=5000;ghost.add(line)
 let highlighted=[],active=-1,last=null,points=[],trail,treeButton
 const clear=()=>{
  for(const [m,old] of highlighted)m.emissive.copy(old)
  highlighted=[];treeButton?.classList.remove('ai-active')
 }
 const state=clip={t:0,start:performance.now(),duration:Math.min(24000,Math.max(2200,rows.length*1550)),paused:false,reset:()=>{clear();tag.textContent='ButterflAI';cursor.classList.remove('ai-tracing')}}
 $('pause').hidden=cursor.hidden=false;$('pause').textContent='Pause';$('replay').textContent='Finish'
 const pathFor=o=>{
  if(o.pts){
    const v=o.pts.map(p=>vec(p.length===2?planeWorld(o,p,o.z):p))
    if(o.type==='polygon')v.push(v[0])
    return v
  }
  if(o.type!=='box')return [vec(o.a),vec(o.b)]
  const a=o.a,b=o.b,indices=[0,1,2].sort((i,j)=>Math.abs(b[j]-a[j])-Math.abs(b[i]-a[i]))
  const [i,j,k]=indices
  const corner=(u,v,w)=>{const q=a.slice();if(u)q[i]=b[i];if(v)q[j]=b[j];if(w)q[k]=b[k];return vec(q)}
  const ring=w=>[[0,0],[1,0],[1,1],[0,1],[0,0]].map(([x,y])=>corner(x,y,w))
  return a[k]===b[k]?ring(0):[...ring(0),...ring(1)]
 }
 const highlight=(id,indices,idx)=>{
  clear();treeButton=buttons[order.get(id)]
  if(treeButton){treeButton.classList.add('ai-active');const parent=treeButton.closest('details');if(parent?.open)parent.scrollTop=treeButton.offsetTop-parent.offsetTop-36}
  const op=ops[order.get(id)],o=project.objects[indices[0]]
  const action=changed?'Edit':o.type==='port'?'Connect':op?.tool==='cut'?'Cut':'Build'
  tag.textContent=action+' · '+(o.operationId||o.name)
  tip.textContent='Construction replay   '+(idx+1)+' / '+rows.length+'   ·   '+(op?.tool||o.type)+'   ·   '+(o.operationId||o.name)
  points=indices.slice(0,70).flatMap(j=>pathFor(project.objects[j]))
  trail=new Float32Array(points.length*3)
  line.geometry.dispose();line.geometry=new T.BufferGeometry()
  line.geometry.setAttribute('position',new T.BufferAttribute(trail,3))
  line.frustumCulled=false
  for(const j of indices)items[j].traverse(obj=>{
    const m=obj.material
    if(m?.emissive){highlighted.push([m,m.emissive.clone()]);m.emissive.setHex(0x085452)}
  })
 }
 const ease=x=>x*x*(3-2*x)
 function frame(now){
   if(clip!==state)return
   if(!state.paused)state.t=Math.max(0,(now-state.start)/state.duration)
   if(state.t>=1){stopReplay();return}
   const n=state.t*rows.length,i=Math.floor(n),u=n-i,[id,indices]=rows[i]
   if(i!==active){
     if(points.length)last=points.at(-1).clone()
     active=i;highlight(id,indices,i)
     rows.forEach(([,members],k)=>members.forEach(j=>{items[j].visible=k<i}))
   }
   const progress=ease(Math.min(1,Math.max(0,(u-.18)/.62)))
   const pos=progress*(points.length-1),j=Math.min(points.length-2,Math.floor(pos))
   const end=u<.18&&last?last.clone().lerp(points[0],ease(u/.18)):points[j].clone().lerp(points[j+1],pos-j)
   for(let l=0;l<=j;l++)points[l].toArray(trail,l*3)
   end.toArray(trail,(j+1)*3);line.geometry.attributes.position.needsUpdate=true
   line.geometry.setDrawRange(0,u<.18?0:j+2)
   indices.forEach((x,k)=>items[x].visible=!!changed||u>=.8||indices.length>1&&k<progress*indices.length)
   cursor.classList.toggle('ai-tracing',u>=.18&&u<.85)
   const p=end.project(camera)
   cursor.style.left=(p.x+1)*50+'%';cursor.style.top=(1-p.y)*50+'%'
   tag.style.left=p.x>.4?'-105%':'0'
   draw();state.frame=requestAnimationFrame(frame)
 }
 state.frame=requestAnimationFrame(frame)
}

click('pause',()=>{clip.paused=!clip.paused;clip.start=performance.now()-clip.t*clip.duration;$('pause').textContent=clip.paused?'Resume':'Pause'});
click('replay',()=>clip?stopReplay():replay());
const ray=new T.Raycaster();let start;
function aim(e){const r=canvas.getBoundingClientRect();ray.setFromCamera(new T.Vector2(2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height),camera)}
const planeAxes=()=>[[0,1,2],[0,2,1],[1,2,0]][$('planeAxis').selectedIndex]
function coordinates(p,h=0){const [i,j,k]=planeAxes(),v=[];v[i]=p[0];v[j]=p[1];v[k]=val('plane')+h;return v}
function xy(e){aim(e);const p=new T.Vector3(),s=val('snap'),[i,j,k]=planeAxes(),normal=[0,0,0];normal[k]=1
 if(s<=0||!ray.ray.intersectPlane(new T.Plane(vec(normal),-val('plane')),p))throw Error('Choose a view facing the work plane and positive snap.')
 return assist(e,p,i,j,k,s)}
function drawModeState(){
 const rect=['box','sheet'].includes(brush)
 if($('rectDims')){
  $('rectDims').hidden=!rect
  $('extend').hidden=rect
  $('exactLength').closest('.pair').style.display=rect?'none':''
  $('rectDepth').parentElement.hidden=brush==='sheet'
  $('rectDepth').value=val('height')>0?val('height'):5
  const [i,j]=planeAxes()
  $('rectU').textContent='XYZ'[i]+' size · mm'
  $('rectV').textContent='XYZ'[j]+' size · mm'
  $('rectW').textContent='XYZ'[planeAxes()[2]]+' depth · mm'
 }
 const types=['box','polygon','wire','cylinder','port','line','sheet']
 for(const b of document.querySelectorAll('#toolsLine [data-command]'))b.classList.toggle('drawing',!!brush&&types[b.dataset.command]===brush)
 for(const [i,b] of Array.from($('brushes').children).entries())b.classList.toggle('drawing',!!brush&&types[i]===brush)
}
function abort(){if($('snapMark'))$('snapMark').hidden=true;brush='';path=[];drawModeState();dispose(ghost);$('tip').textContent='';orbit.enableRotate=true;canvas.style.cursor='';draw()}
function preview(points){
 dispose(ghost);const pts=points.map(p=>vec(coordinates(p)));
 if(pts.length===2&&['box','sheet'].includes(brush)){
  const [a,b]=points, h=brush==='box'?val('height'):0
  const ring=[a,[a[0],b[1]],b,[b[0],a[1]],a]
  pts.splice(0,2,...ring.map(p=>vec(coordinates(p))))
  if(h)pts.push(...ring.map(p=>vec(coordinates(p,h))))
  const dr=Math.abs(b[0]-a[0]),ds=Math.abs(b[1]-a[1])
  $('tip').textContent=brush+'   '+dr.toFixed(3)+' × '+ds.toFixed(3)+(h?' × '+h:'')+' mm'
 }
 if(pts.length>1)ghost.add(new T.Line(new T.BufferGeometry().setFromPoints(pts),new T.LineBasicMaterial({color:0x65ffdc,depthTest:false})));
 for(const pt of pts){let m=new T.Mesh(new T.SphereGeometry(extent*.006),new T.MeshBasicMaterial({color:0x69ffcf,depthTest:false}));m.position.copy(pt);ghost.add(m)}draw()
}
function finish(){
 if(!brush)return;const z=val('plane'),h=brush==='sheet'?0:val('height'),type=brush==='line'?'wire':brush==='sheet'?'box':brush,o={type,name:brush+' '+(items.length+1),er:['wire','port'].includes(type)?0:val('medium')};
 if(brush==='box'&&!(h>0))throw Error('Choose a positive depth for a box, or use Sheet.')
 if(type==='box'&&path.length===2&&path[0].some((v,i)=>v===path[1][i]))throw Error('Pick opposite corners with nonzero width and length.')
 if(type==='polygon'&&path.length>3&&path[0].every((v,i)=>v===path.at(-1)[i]))path.pop();if(path.length<(type==='polygon'?3:2))throw Error('Add more points.');
 if(type==='polygon'){const normal=planeAxes()[2];Object.assign(o,{pts:normal===1?path.map(([x,z])=>[z,x]):path,z,h,normal})}
 else if(type==='wire')o.pts=path.map(p=>coordinates(p));
 else {o.a=coordinates(path[0]);o.b=coordinates(path[1],h)}
 if(['wire','cylinder'].includes(type)){
  o.r=val('rad');if(!(o.r>0))throw Error('Enter a positive radius in mm.')
 }
 if(type==='port'&&o.a.filter((v,i)=>v!==o.b[i]).length!==1)throw Error('Align the port with one axis. Hold Shift for a straight feed.')
 const d=clone(project);delete d.recipe;d.objects.push(o);const solid=brush==='box';set(d,items.length,false);if(solid)fit('iso')
}
for(const type of ['box','polygon','wire','cylinder','port','line','sheet']){
 const b=document.createElement('button');b.textContent='+ '+({line:'Line',box:'Box',sheet:'Sheet',wire:'Wire path',polygon:'Polygon',cylinder:'Cylinder',port:'Port'}[type]);$('brushes').append(b);b.onclick=()=>{stopReplay();abort();fit(['top','front','right'][$('planeAxis').selectedIndex]);brush=type;drawModeState();orbit.enableRotate=false;canvas.style.cursor='crosshair'
 if(type==='box'&&!(val('height')>0))$('height').value=5
 if(type==='sheet'||type==='polygon'||type==='port'||type==='cylinder')$('height').value=0
 $('tip').textContent=({line:'Line · Pick two endpoints · Shift locks 90°',box:'Box · Pick opposite corners · Set depth on the left',sheet:'Sheet · Pick opposite corners',wire:'Wire path · Pick points, then Enter',polygon:'Polygon · Pick points, then Enter'}[type]||'Click the first point · '+type)
 $('planeAxis').scrollIntoView({block:'start'})}
}
canvas.addEventListener('pointerdown',e=>{start=[e.clientX,e.clientY]});
canvas.addEventListener('pointermove',e=>{if(brush)try{const p=xy(e);drawSnapCue(p);$('tip').textContent=snapHint+' · '+p.join(', ')+' mm';preview([...path,p])}catch{}})
canvas.addEventListener('pointerup',e=>{
 if(!start||e.button!==0||Math.hypot(e.clientX-start[0],e.clientY-start[1])>4)return;
 try{
  if(brush){const point=xy(e);if(path.length&&point.every((t,i)=>t===path.at(-1)[i])&&!(['port','cylinder'].includes(brush)&&val('height')))return;path.push(point);preview(path);if(!['wire','polygon'].includes(brush)&&path.length>=2)finish()
   else if(path.length===1)$('tip').textContent='First point set · Pick the next point'}
  else{aim(e);const m=ray.intersectObjects(items,true).find(hit=>hit.object.isMesh&&hit.object.parent.visible);if(m)select(m.object.userData.index)}
 }catch(e){notify(e.message);if(brush&&path.length>=2){path.pop();preview(path)}else abort()}
});
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&brush&&!$('modal').open&&!e.target.matches('input,textarea,select,button')){e.preventDefault();$('finish').click()}})
$('planeAxis').addEventListener('change',()=>{if(brush){path=[];dispose(ghost);drawModeState();fit(['top','front','right'][$('planeAxis').selectedIndex])}})
click('finish',finish);click('abort',abort);click('blank',()=>set(model(17)));
document.addEventListener('keydown',e=>{if(e.key==='Escape'){abort();stopReplay()}});
function switchMode(k){
 mode=k;window.cadRefresh?.();abort();stopReplay();tab(k==='manual'?'Draw':k==='expert'?'Simulation':'Model')
 for(const id of ['general','manual','expert'])$(id).classList.toggle('sel',id===k)
 $('guided').hidden=k==='manual';$('templates').hidden=k!=='general';$('manualTools').hidden=k==='general'
 $('labPanel').classList.toggle('activeLab',k==='expert');advancedView(k==='expert')
 if(k==='manual')$('manualTools').closest('aside').scrollTop=0
}
for(const k of ['general','manual','expert'])click(k,()=>switchMode(k))
function referenceToProject(p){
 const d=model(17,p.freq),g=RF.geometry(p);d.name='Specialist '+p.kind;d.z0=p.z0;
 for(const s of g.shapes){
   const sub=s.layer==='substrate';
   d.objects.push({name:s.id,type:'polygon',er:sub?p.er:0,loss:sub?p.tanD:0,pts:s.points,z:s.z,h:sub?p.h:0})
 }
 for(const [x,y,z] of g.ports)d.objects.push({name:'Port',type:'port',er:0,a:p.kind==='dipole'?[0,-p.gap/2,0]:[x,y,0],b:p.kind==='dipole'?[0,p.gap/2,0]:[x,y,z]});
 set(d,0,true,true);notify('Geometry copied. Solver drives one port at a time.')
}
$('family').innerHTML=catalog.map((s,i)=>'<option value="'+i+'">'+s+'</option>').join('');$('family').value=2;
const hint=()=>{$('hint').textContent=({2:'Ideal throat drive. Center sets geometry scale, not a guaranteed band edge.',4:'Count sets directors.',5:'Count sets turns.',9:'Count sets turns per arm.',12:'Count × rows. Independent feeds.',13:'Count sets the number of dipoles.',14:'Stepped PEC walls with an ideal probe.',15:'Count sets elements, minimum four.'})[val('family')]||'Only settings applicable to this family affect its geometry.'};
$('family').onchange=hint;hint();
const settings=()=>['freq','er','h','count','rows'].map(val);
function templateGap(t){
 if(/vivaldi/i.test(t)&&/antipodal|dual[\s-]*pol/i.test(t))return 'The library has a single-port coplanar Vivaldi. It cannot build the requested Vivaldi layers or dual polarization. Try Research & design to draft custom parts, or draw the layers and feeds in CAD. Verify the design before solving.'
 if(/antipodal|fractal|slot(ed|ted)? patch|sierpinski|parabolic/i.test(t))return 'This geometry is outside the starter library. Use CAD to draw it and define feeds.'
 return ''
}
function unavailable(){
 const why=templateGap($('prompt').value)
 if(why)modal('No matching template','<p>'+esc(why)+'</p><p>Your project is unchanged. No simulation has run.</p>')
 return !!why
}
async function requestDraft(data,show){
 const dialog=$('modal'),ctrl=new AbortController(),start=Date.now()
 modal(data.specOnly?'Choosing a starter':'Drafting geometry','<p id="elapsed"></p><p>Running locally. Larger projects can take several minutes. No changes are applied automatically.</p><button id="stopWait">Stop waiting</button>')
 const label=$('elapsed'),tick=()=>label.textContent=data.model+' · '+Math.floor((Date.now()-start)/1000)+' s elapsed · 4 min response limit'
 tick()
 const interval=setInterval(tick,1000),stop=()=>ctrl.abort(),timer=setTimeout(stop,245000)
 dialog.addEventListener('close',stop)
 $('stopWait').onclick=()=>{stop();dialog.close();notify('Stopped waiting. Ollama may still be processing locally.')}
 try{
  const result=await api('ai',data,ctrl.signal)
  if(!ctrl.signal.aborted)await show(result,ctrl.signal)
 }catch(e){
  if(!dialog.open||!label.isConnected)return
  const msg=/timed? ?out|abort/i.test(e.message)?'The four-minute wait expired before a complete reply arrived. Try a smaller project or a shorter request.':e.message
  modal('No usable draft','<p>'+esc(msg)+'</p><p>Project unchanged. Check that Ollama is running with '+esc(data.model)+' installed. For a known family, Build works without AI.</p>')
 }finally{clearInterval(interval);clearTimeout(timer);dialog.removeEventListener('close',stop)}
}
click('generate',()=>{
 if(unavailable())return
 const d=interpret($('prompt').value,settings());$('family').value=catalog.indexOf(d.name);hint();$('freq').value=d.freq;
 const sub=d.objects.find(o=>o.er>1);if(sub){$('er').value=sub.er;$('h').value=sub.b[2]}
 set(d,0,true,true);notify('Built '+d.name+'. Verify scale and feed before solving.')
});
click('build',()=>set(model(val('family'),...settings()),0,true,true));
for(const id of ['center','span','res','steps','active','z0'])$(id).onchange=()=>{try{
 const d=clone(project);d[id==='center'?'freq':id]=val(id)/(id==='span'?100:1);set(d,selected,false)
}catch(e){notify(e.message);rebuild(false)}};
function nativeActions(editor,apply,verify,status){
 apply.insertAdjacentHTML('beforebegin','<div class="pair"><label>CAD strip pitch · mm<input id="nativePitch" type="number" min=".001" value=".5" step=".1"></label><label>Grid cells per wavelength<input id="nativeRes" type="number" min="12" max="80" value="26"></label></div><div class="pair"><button id="nativeBuild">Build in FreeCAD</button><button id="nativeRun" class="primary">Build, verify & solve</button></div><p>Creates a new editable document. Solve imports its geometry and replaces the active model. Conversion warnings pause for review.</p>')
 const build=$('nativeBuild'),run=$('nativeRun')
 async function processCAD(solve){
  if(running||study?.active||portBatch||tuning){status.textContent='Finish the current job first.';return}
  const d=JSON.parse(editor.value)
  validate(d)
  const pitch=val('nativePitch'),res=val('nativeRes')
  if(!Number.isInteger(res)||res<12||res>80||pitch<.001||pitch>1000)throw Error('Check pitch and grid resolution.')
  const before=revision
  run.disabled=build.disabled=verify.disabled=editor.disabled=apply.disabled=true
  try{
   status.textContent='Creating an editable FreeCAD document…'
   const a=await api('native',{mode:solve?'assemble':'build',project:d})
   if(!editor.isConnected||!$('modal').open)return
   if(!solve){window.studioReturn?.();$('modal').close();cadLink={shape:JSON.stringify(d.objects),name:a.document};status.textContent='Created '+a.document+' · '+a.key+'. Select visible bodies and choose Send selection to Studio to review edits.';return}
   status.textContent='Reading STEP geometry and checking the native grid…'
   const c=await api('freecad',{action:'convert',key:a.key,pitch})
   const candidate={...d,res,steps:Math.max(24000,d.steps),objects:c.objects,freeCAD:{snapshot:a.key,pitch,stats:c.stats}}
   for(const key of ['variables','bodies','recipe','solidRecipe'])delete candidate[key]
   validate(candidate)
   rememberCAD(candidate,{key:a.key,name:a.document})
   const {info,report}=await api('verify',candidate)
   if(!editor.isConnected||!$('modal').open||before!==revision)return
   if(report.errors.length)throw Error(report.errors.join(' '))
   const warnings=[...new Set([...report.warnings,...info.warnings,...c.stats.filter(b=>Math.abs(b.error)>1).map(b=>b.name+' · volume difference '+b.error.toFixed(2)+'%')])]
   if(warnings.length){
    editor.value=JSON.stringify(candidate,null,2);apply.disabled=false
    status.textContent='CAD converted. Solve paused. '+warnings.join(' ')+' Review before applying and running manually.'
    return
   }
   status.textContent='Starting openEMS…'
   const grid=await api('run',candidate)
   set(candidate,0,true);$('modal').close();meshInfo(grid);running=true;await poll()
  }finally{run.disabled=build.disabled=verify.disabled=editor.disabled=false}
 }
 for(const btn of [build,run])btn.onclick=()=>processCAD(btn===run).catch(e=>{status.textContent=e.message})
}


function reviewAi(d,title){
 jsonEditor(d,title)
 const editor=$('json'),apply=$('confirm'),status=$('invalid')
 apply.insertAdjacentHTML('beforebegin','<button class="wide" id="verifyDraft">Verify draft with openEMS</button>')
 const verify=$('verifyDraft')
 nativeActions(editor,apply,verify,status)
 apply.disabled=true
 editor.oninput=()=>{apply.disabled=true;status.textContent='Draft changed. Verify again.'}
 verify.onclick=async()=>{
  const snapshot=editor.value
  verify.disabled=true;apply.disabled=true;status.textContent='Checking your 3D model and feed contacts with openEMS…'
  try{
   const obj=JSON.parse(snapshot)
   validate(obj)
   const {report,info}=await api('verify',obj)
   if(editor.value!==snapshot)return
   status.textContent=[report.errors.length?'Verification failed':'Model ready · Native preflight passed · '+info.cells+' nodes. No performance or convergence guarantee.',...report.errors,...report.warnings,...info.warnings].join(' ')
   apply.disabled=!!report.errors.length
  }catch(e){status.textContent=e.message}
  finally{verify.disabled=false}
 }
}
function jsonEditor(d,title){
 modal(title,'<p>Review coordinates, material, port orientation and units before accepting. Geometry is data only.</p><textarea id="json" rows="19" style="font:12px monospace"></textarea><button id="confirm" class="primary wide">Apply project</button><p id="invalid"></p>');
 $('json').value=JSON.stringify(d,null,2);click('confirm',()=>{try{set(JSON.parse($('json').value),0,true,false);$('modal').close()}catch(e){$('invalid').textContent=e.message}})
}
click('edit',()=>jsonEditor(project,'Edit project'));
function load(fn){
 const f=$('file');f.value='';f.accept='.json';f.onchange=async()=>{if(!f.files.length)return;try{if(f.files[0].size>5000000)throw Error('5 MB file limit');const incoming=JSON.parse(await f.files[0].text())
 for(const r of (Array.isArray(incoming?.columns)?incoming.columns:[incoming]))if(r?.rows){delete r.study;delete r.evidence;delete r.quality;r.imported=true}
 fn(incoming)}catch(e){notify(e.message)}};f.click()
}
click('open',()=>load(d=>{
 if(d.kind==='ButterflAI-network-v1'){restoreNetwork(d.columns);return}
 if(d.rows&&d.project){result=checkResult(d);set(result.project);return}
 set(d.project||d,0,true,true)
}));
function save(name,data){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data]));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)}
async function api(route,data={},signal){
 if(!online)throw Error('Use the ButterflAI desktop shortcut.');
 const r=await fetch('/'+route,{signal,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const res=await r.json();if(!r.ok)throw Error(res.error);return res
}
click('ollama',()=>{
 if(!online)throw Error('Launch the local server first. See README.md.');
 modal('Local AI · custom draft','<p>Qwen attempts a complete editable geometry from your prompt. For a new design, skip the current coordinates to reduce processing time. It can time out or produce incorrect geometry. This does not run openEMS.</p><p>'+esc(templateGap($('prompt').value))+'</p><label>Draft mode<select id="aiBase"><option value="fresh">New design · prompt only</option><option value="edit">Edit current geometry · slower</option></select></label><label>Installed model<input id="modelName" value="qwen3:4b"></label><button id="ask" class="primary wide">Draft geometry</button>')
 $('aiBase').value=/^\s*(create|make|design|build|generate|new)\b/i.test($('prompt').value)?'fresh':'edit'
 click('ask',()=>requestDraft({model:$('modelName').value,prompt:$('prompt').value,project:$('aiBase').value==='fresh'?{}:project},d=>{
  if(/dual[\s-]*pol/i.test($('prompt').value)&&d.objects.filter(o=>o.type==='port').length<2)throw Error('The draft lacks two independent polarization ports. Check the feed design in CAD.')
  reviewAi(d,'Review AI geometry')
 }))
});
click('save',()=>{
 stopReplay();
 modal('Export','<button class="wide" id="jsonOut">Editable project · JSON</button><button class="wide" id="xmlOut">openEMS input · XML</button><button class="wide" id="stepProject">CAD assembly · STEP</button><button class="wide" id="stl">Geometry preview · STL</button><button class="wide" id="png">Viewport · PNG</button><p>STEP exports bodies and sheets without ports. Wire segments are individual cylinders. STL is a tessellated visualization including ports. Sheets may have zero thickness. XML needs the Python bridge.</p>');
 const name=project.name.replace(/[^A-Za-z0-9_-]/g,'_');
 click('jsonOut',()=>save(name+'.json',JSON.stringify(project,null,2)));
 click('xmlOut',async()=>save(name+'.xml',(await api('mesh',project)).xml));
 click('stepProject',async()=>{const b=$('stepProject');b.textContent='Building STEP…';b.disabled=true;const a=project.construction?await api('construction',{action:'step',project}):await api('solid',{assembly:project});save(name+'.step',Uint8Array.from(atob(a.step),c=>c.charCodeAt(0)));b.textContent=a.count+' shapes exported';b.disabled=false})
 click('stl',()=>save(name+'.stl',new STLExporter().parse(group)));
 click('png',()=>{draw();canvas.toBlob(b=>save(name+'.png',b))})
});
click('mesh',async()=>{
 const r=await api('mesh',project);meshInfo(r.info);
 modal('Mesh preflight','<h2>'+r.info.shape.join(' × ')+' nodes</h2><p>'+r.info.cells.toLocaleString()+' grid nodes · minimum step '+r.info.minstep.toPrecision(4)+' mm</p><p>'+esc(r.info.warnings.join(' '))+'</p><p>Port endpoints checked against nominal metal. Inspect the actual grid and verify continuity and convergence.</p><select id="projection"><option>XY</option><option>XZ</option><option>YZ</option></select><canvas id="gridView" width="600" height="330" style="width:100%;background:#08141e"></canvas><p>Amber markers show feed locations. Teal lines follow the solver mesh.</p><button class="wide" id="downloadXML">Download XML</button>');click('downloadXML',()=>save('model.xml',r.xml))
 const doc=new DOMParser().parseFromString(r.xml,'application/xml')
 const axes=[...'XYZ'].map(x=>doc.querySelector(x+'Lines').textContent.split(',').map(Number))
 function gridPlot(){
  const pen=$('gridView').getContext('2d'),[i,j]=[[0,1],[0,2],[1,2]][$('projection').selectedIndex]
  const a=axes[i],b=axes[j],w=a.at(-1)-a[0],h=b.at(-1)-b[0],s=Math.min(570/w,300/h),x=t=>300+(t-a[0]-w/2)*s,y=t=>165-(t-b[0]-h/2)*s
  pen.clearRect(0,0,600,330);pen.strokeStyle='#235260';pen.beginPath()
  for(let v of a){pen.moveTo(x(v),y(b[0]));pen.lineTo(x(v),y(b.at(-1)))}
  for(let v of b){pen.moveTo(x(a[0]),y(v));pen.lineTo(x(a.at(-1)),y(v))}
  pen.stroke();pen.strokeStyle='#ffbf69';pen.lineWidth=3
  for(const o of project.objects.filter(q=>q.type==='port')){pen.beginPath();pen.arc(x(o.a[i]),y(o.a[j]),4,0,2*Math.PI);pen.moveTo(x(o.a[i]),y(o.a[j]));pen.lineTo(x(o.b[i]),y(o.b[j]));pen.stroke()}pen.lineWidth=1
 }
 $('projection').onchange=gridPlot;gridPlot()
});
function meshInfo(i){$('solverNotes').textContent=i.shape.join(' × ')+' nodes · '+i.minstep.toPrecision(3)+' mm min. '+i.warnings.join(' ')}
let lastFolder='',log='',pending=null;
const networkIndex=new WeakMap()
function restoreNetwork(cols){
 if(!Array.isArray(cols)||cols.length<2||cols.length>64)throw Error('Invalid drive count.')
 const signature=d=>JSON.stringify({...d,active:1,fields:false})
 for(const [i,col] of cols.entries()){
  checkResult(col)
  if(col.project.active!==i+1||col.rows[0].length!==3+cols.length||signature(col.project)!==signature(cols[0].project)||col.rows.some((r,k)=>r[0]!==cols[0].rows[k][0]))throw Error('Drive columns must match in geometry, settings and frequency grid.')
 }
 for(const c of cols)networkIndex.set(c,cols)
 result=cols[0];set(result.project);meshInfo(result.info)
}
function checkResult(r){
 validate(r.project);
 if(!Array.isArray(r.rows)||r.rows.length!==101||r.rows.some(row=>row.length!==3+r.project.objects.filter(o=>o.type==='port').length||!row.slice(0,3).every(Number.isFinite)||row.slice(3).some(s=>s.length!==3||!s.every(Number.isFinite)))||!Array.isArray(r.warnings))throw Error('Invalid result file.');
 return r
}
function plot(reflow=false){
 if(!result)return;
 if(reflow!==true)window.refreshLayout?.();
 if(result.study&&JSON.stringify(result.project)===JSON.stringify(project)&&Array.isArray(result.study.rows))$('levels').textContent=result.study.rows.map(meshStudyLine).join('\n')+'\n'+result.study.note
 const {rows,project:d,warnings}=result,old=JSON.stringify(d)!==JSON.stringify(project),num=rows[0].length-3,idx=Math.min(num,+$('receive')?.value||d.active),j=idx+2;
 const target=rows[50],best=rows.reduce((a,b)=>a[j][2]<b[j][2]?a:b);
 $('results').innerHTML='<div class="row spread"><b>'+esc(d.name)+(old?' · prior geometry/settings':'')+'</b><select id="receive">'+Array.from({length:num},(_,i)=>'<option value="'+(i+1)+'">S('+(i+1)+','+d.active+')</option>').join('')+'</select></div><canvas id="chart"></canvas><small id="reading"></small><p id="caution"></p><div class="row wide"><button id="csv">CSV</button><button id="s1p">S1P</button><button id="saveRun">Save run</button><button id="loadrun">Import run</button></div>';
 const evidence=document.createElement('div')
 const stable=!old&&!result.imported&&result.study?.verified&&result.study?.stable&&result.study.rows.at(-1)?.id===result.folder
 const center=rows[50][2+d.active][2],quality=result.quality
 evidence.style.cssText='margin:8px 0;padding:9px 12px;border-radius:6px;font-size:13px;line-height:1.5;background:#eef3fc;color:#142746'
 evidence.textContent=[old?'Previous model or grid':null,quality?.decayed?'−50 dB decay confirmed':'Decay unconfirmed',stable?'Mesh stable · driven column':'Mesh convergence unconfirmed',quality?.edge?'Minimum at sweep edge · widen span':null,(center<=-10?'Meets':'Misses')+' −10 dB at '+d.freq+' GHz ('+center.toFixed(2)+' dB)',warnings.length?'Review solver warnings':null].filter(Boolean).join('   ·   ')
 const band=rows.map(row=>row[d.active+2][2])
 evidence.textContent+=' · '+rows[0][0].toFixed(3)+'–'+rows.at(-1)[0].toFixed(3)+' GHz · worst '+Math.max(...band).toFixed(2)+' dB · '+band.filter(x=>x<=-10).length+'/'+band.length+' samples ≤ −10 dB'
 if(result.imported)evidence.textContent='Imported data · local verification unavailable. '+evidence.textContent
 else if(result.info?.provenance)evidence.textContent+=' · openEMS '+result.info.provenance.version+' · mesh '+result.info.provenance.meshSHA256.slice(0,10)
 $('chart').before(evidence)
 $('caution').textContent=[...new Set([...warnings,...(result.info?.warnings||[])])].join(' ')+' '+responseSummary(result);$('receive').value=idx;$('receive').onchange=plot;
 $('caution').style.color='#ffc880'
 $('results').firstChild.insertAdjacentHTML('beforeend','<button id="reportsBtn">Plots · VSWR · Smith</button><button id="rr">'+(result.radiation?'Fields & gain':'No fields · setup')+'</button>')
 if(networkIndex.has(result))$('reportsBtn').textContent='Full matrix · VSWR · Smith'
 click('reportsBtn',reports);click('rr',()=>$(result.radiation?'radiation':'domain').click())
 const c=$('chart'),w=c.clientWidth,h=c.clientHeight;c.width=w*2;c.height=h*2;
 const ctx=c.getContext('2d');ctx.scale(2,2);ctx.font='11px monospace';
 const floor=Math.max(-120,Math.floor(best[j][2]/10)*10-10),ceiling=Math.max(0,Math.ceil(Math.max(...rows.map(r=>r[j][2]))/10)*10);
 const X=i=>42+i*(w-60)/100,Y=y=>12+(h-40)*(ceiling-y)/(ceiling-floor);
 ctx.fillStyle='#90abbd';ctx.strokeStyle='#2e4250';ctx.textAlign='right';
 for(let i=0;i<=4;i++){let v=ceiling+(floor-ceiling)*i/4;ctx.fillText(v,35,Y(v)+4);ctx.beginPath();ctx.moveTo(42,Y(v));ctx.lineTo(w-18,Y(v));ctx.stroke()}
 for(let i=0;i<101;i+=25){ctx.textAlign=i===100?'right':'center';ctx.fillText(rows[i][0].toFixed(3),X(i),h-8)}
 ctx.strokeStyle='#63e5c3';ctx.lineWidth=2;ctx.beginPath();rows.forEach((r,i)=>ctx.lineTo(X(i),Y(r[j][2])));ctx.stroke();
 function read(r){$('reading').textContent=r[0].toFixed(4)+' GHz · '+r[j][2].toFixed(2)+' dB · Zin '+r[1].toFixed(2)+(r[2]<0?' − j':' + j')+Math.abs(r[2]).toFixed(2)+' Ω'}
 read(target);c.onpointermove=e=>read(rows[Math.min(100,Math.max(0,Math.round((e.offsetX-42)*100/(w-60))))]);c.onpointerleave=()=>read(target);
 click('csv',()=>save('response.csv',['GHz,R_ohm,X_ohm,'+rows[0].slice(3).map((_,i)=>['re','im','dB'].map(k=>'S'+(i+1)+'_'+d.active+'_'+k).join(',')).join(','),...rows.map(row=>row.flat().join(','))].join('\n')));
 click('s1p',()=>save('driven.s1p',['! Driven reflection only, remaining ports terminated','# GHz S RI R '+d.z0,...rows.map(r=>[r[0],...r[d.active+2].slice(0,2)].join(' '))].join('\n')));
 click('saveRun',()=>networkIndex.has(result)?save('network.json',JSON.stringify({kind:'ButterflAI-network-v1',columns:networkIndex.get(result)})):save('result.json',JSON.stringify(result)));click('loadrun',loadResult)
}
function loadResult(){load(r=>{result=checkResult(r);plot();notify('Imported run. Verify the source of the data.')})}
click('loadrun',loadResult);
async function poll(){
 try{
  const s=await api('state');running=['running','processing'].includes(s.stage);
  $('backend').textContent=s.available?'● openEMS · local executable':'Bridge ready · solver not found';$('backend').className=s.available?'green':'';
  $('solve').textContent=running?'Stop':'Simulate';log=s.log||'';reportLive(s);
  if(running){$('job').textContent=s.stage+' · '+(log.trim().split('\n').pop()||'Initializing');setTimeout(poll,1100)}
  else if(s.stage==='done'&&lastFolder!==s.result.folder){
   lastFolder=s.result.folder;result=checkResult(s.result);$('job').textContent='Run saved · '+lastFolder;plot();if(portBatch)await matrixNext(s.result);else if(tuning?.sizing)await sizeStep(s.result);else if(tuning)await stepTune(s.result);else if(study?.active)await continueStudy(s.result)
  }else if(s.stage==='error'||s.stage==='cancelled'){if(study)study.active=false;portBatch=null;if(tuning?.sizing)sizeStatus(s.error||'Sizing stopped');tuning=null;$('job').textContent=s.error||'Stopped'}
 }catch(e){$('backend').textContent='Bridge disconnected';notify(e.message);if(running)setTimeout(poll,3000)}
}
$('job').onclick=()=>{if(log)modal('Solver log','<pre>'+esc(log)+'</pre>')};
click('solve',async()=>{
 if(running){if(study)study.active=false;portBatch=null;if(tuning?.sizing)sizeStatus('Sizing cancelled. Original retained.');tuning=null;await api('stop');return}
 await verifyDesign(true)
});
$('help').title='Studio handbook and limitations';
click('help',()=>{modal('ButterflAI · Guide','<iframe id="handbook" title="Studio handbook"></iframe>');$('handbook').srcdoc=new TextDecoder().decode(Uint8Array.from(atob('GUIDEBOOK64'),c=>c.charCodeAt(0)))})
const studioLogo=document.querySelector('header .logo')
studioLogo.title='Play butterfly films · closing and opening alternate';studioLogo.style.cursor='pointer';studioLogo.onclick=()=>window.replaySky()

let tuning=null;
click('tune',()=>{
 if(project.construction){window.cadTune();return}
 if(!online)throw Error('Start the Python bridge and install openEMS first.');
 if(running||portBatch||tuning||study?.active)throw Error('Wait for the current run.');
 modal('Full-wave Bayesian tuning','<p>Minimize center-frequency reflection within a bounded range. Axis scaling changes coordinates only. Wire radius changes all wire radii together. The first solve uses the current dimensions. If a different scale wins, four additional solves recheck both designs on two finer grids. Later trials train a Gaussian process on openEMS results. Review fabrication constraints and efficiency separately.</p><div class="pair"><label>Solves (4–16)<input type="number" id="budgetEM" value="5"></label><label>Range ± %<input type="number" id="rangeEM" value="15"></label></div><label>Parameter<select id="targetEM"><option value="all">Uniform scale</option><option value="0">X extent</option><option value="1">Y extent</option><option value="2">Z extent</option><option value="radius">Wire radius</option></select></label><button id="startEM" class="primary wide">Start solver loop</button>');
 if(project.objects.some(o=>o.formulas)){
    $('targetEM').replaceChildren()
    for(const line of (project.variables||'').split('\n')){
      const [k,x]=line.split('=')
      if(/^[a-zA-Z]\w*$/.test(k.trim())&&Number.isFinite(+x)&&+x!==0)$('targetEM').add(new Option(k.trim()+' · '+x.trim(),'var:'+k.trim()))
    }
    if(!$('targetEM').options.length)throw Error('Define a nonzero numeric variable or detach formulas before tuning.')
 }
 click('startEM',async()=>{
  if($('targetEM').value.startsWith('var:'))for(let sign of [-1,1])await api('parameter',{project,key:$('targetEM').value.slice(4),factor:1+sign*val('rangeEM')/100})

  const count=val('budgetEM'),range=val('rangeEM')/100;if(project.res>45)throw Error('Begin at 45 cells per wavelength or fewer for the 2× comparison.');
  if(!Number.isInteger(count)||count<4||count>16||range<.01||range>.5)throw Error('Use 4–16 trials and a 1–50% range.');
  $('modal').close();tuning={parameter:$('targetEM').value,d:clone(project),count,range,records:[],rev:revision};await stepTune()
 })
});
async function stepTune(r){
 const t=tuning,records=t.records;
 try{
  if(t.rev!==revision)throw Error('Search paused by an edit. Restart from the revised geometry.');
  if(r){
    if(r.warnings.length)throw Error('Search stopped. Review solver warnings first.');
    const [re,im,db]=r.rows[50][2+r.project.active];
    records.push({x:t.x,factor:t.factor,score:re*re+im*im,db,run:r});
  }
  const best=records.slice().sort((a,b)=>a.score-b.score)[0];
  if(records.length>=t.count){
    const screening=records.slice(0,t.count),winner=screening.reduce((a,b)=>a.score<b.score?a:b);
    if(winner.x!==.5&&records.length<t.count+4){
      const source=(records.length-t.count)%2===0?screening[0]:winner,d=clone(source.run.project);
      d.res=records.length<t.count+2?Math.ceil(d.res*1.5):Math.max(36,d.res*2);t.x=source.x;t.factor=source.factor;
      $('tuneLog').textContent='Checking '+((records.length-t.count)%2===0?'original':'candidate')+' at '+d.res+' cells / λ';
      running=true;meshInfo(await api('run',d));await poll();return
    }
    tuning=null;
    const checks=records.slice(t.count),stable=(a,b)=>{
      const minimum=o=>o.run.rows.reduce((x,y)=>x[2+o.run.project.active][2]<y[2+o.run.project.active][2]?x:y)
      const x=minimum(a),y=minimum(b)
      const delta=Math.max(...a.run.rows.flatMap((row,i)=>row.slice(3).map((q,k)=>Math.hypot(q[0]-b.run.rows[i][k+3][0],q[1]-b.run.rows[i][k+3][1]))))
      return delta<(t.d.deltaS||.02)&&Math.abs(x[0]/y[0]-1)<.005&&a.run.rows.every((v,i)=>Math.abs(v[2+a.run.project.active][2]-b.run.rows[i][2+b.run.project.active][2])<1)&&Math.abs(a.db-b.db)<.5&&Math.abs(x[2+a.run.project.active][2]-y[2+b.run.project.active][2])<.5&&![a.run.rows[0],a.run.rows[100],b.run.rows[0],b.run.rows[100]].includes(x)&&![b.run.rows[0],b.run.rows[100]].includes(y)
    },won=checks.length===4&&checks[1].score<checks[0].score&&checks[3].score<checks[2].score&&stable(checks[0],checks[2])&&stable(checks[1],checks[3]);
    const chosen=checks.length===0?screening[0]:checks[2+Number(won)];
    const note=won?'Candidate improved on all three grids. Further convergence testing still required.':checks.length?'Rejected. The gain reversed or the last two grids were not stable. Keep the original design.':'No improvement in the sampled designs.';
    $('tuneLog').textContent=note;
    modal('Review full-wave trials','<pre>Scale   Grid   Center reflection (dB)'+records.map(q=>'\n'+q.factor.toFixed(4)+'    '+q.run.project.res+'     '+q.db.toFixed(3)).join('')+'</pre><p>'+note+' Each trial is saved under runs/.</p><button id="applyTune" class="primary wide">'+(won?'Apply candidate':'Keep original')+' and show result</button><button id="saveTune" class="wide">Save trial data</button>');
    click('saveTune',()=>save('tuning.json',JSON.stringify(records)));
    click('applyTune',()=>{$('modal').close();result=chosen.run;set(result.project,0,true,true);meshInfo(result.info)});return
  }
  let x=[.5,0,1][records.length];
  if(x==null){
    const gp=new Optimizer.GaussianProcess(records.map(q=>[q.x]),records.map(q=>q.score));
    let high=-1;
    for(let k=1;k<100;k++){
      const u=k/100;if(records.some(q=>Math.abs(q.x-u)<.009))continue;
      const {mean,sigma}=gp.predict([u]),gain=Optimizer.expectedImprovement(best.score,mean,sigma);
      if(gain>high){high=gain;x=u}
    }
  }
  t.x=x;t.factor=1+t.range*(2*x-1);
  let d=clone(t.d);
  if(x!==.5&&t.parameter.startsWith('var:'))d=await api('parameter',{project:d,key:t.parameter.slice(4),factor:t.factor})
  else if(x!==.5){
   const key=t.parameter
   if(key==='radius'&&!d.objects.some(o=>o.type==='wire'))throw Error('Select a model with a wire')
   delete d.recipe
   for(const o of d.objects){
    if(key==='radius'){if(o.type==='wire')o.r*=t.factor;continue}
    move(o,(k,j)=>key==='all'||j===+key?+(k*t.factor).toFixed(7):k)
    if(o.r&&key==='all')o.r*=t.factor
    if(o.h&&(key==='all'||key==='2'))o.h*=t.factor
   }
  }
  $('tuneLog').textContent='Trial '+(records.length+1)+' / '+t.count+' · ×'+t.factor.toFixed(4)+(best?' · best '+best.db.toFixed(1)+' dB':'');
  running=true;const info=await api('run',d);meshInfo(info);await poll();
 }catch(e){tuning=null;running=false;$('tuneLog').textContent=e.message}
}
click('example',()=>{
 const r=checkResult(JSON.parse(atob("DEMODATA")));
 result=r;set(r.project,0,true,true);meshInfo(r.info);notify('Recorded two-port openEMS example. Select S(2,1) for transmission.')
});
const panel=document.createElement('section')
panel.id='labPanel'
panel.innerHTML=`<h3>FULL-WAVE LAB</h3><div class="pair"><button id="domain">Domain</button><button id="refine">Refine ×3</button><button id="radiation">Fields & gain</button><button id="ledger">Run history</button></div><p id="summary"></p><div id="levels"></div>`
$('mesh').parentNode.after(panel)
const tools=document.createElement('div')
tools.innerHTML='<div id="catalogTools" class="pair"><button id="stock">Substrates</button><button id="recipe">Parameters</button><button id="patternCAD">Array / mirror</button><button id="analytical">Analytical lab</button></div>'
$('templates').before(tools)
click('domain',()=>{
 modal('Simulation domain',`<label>Boundary<select id="bc"><option value="open">Open air · PML 8</option><option value="closed">Closed enclosure · PEC</option></select></label><label>Closed wall clearance in mm<input type="number" id="pad" min=".1" value="${+project.clearance||20}"></label><label><input type="checkbox" style="width:auto" id="far" ${project.fields?'checked':''}> Capture radiation and XZ fields at center frequency</label><p>Far field requires open air. Closed PEC walls surround the entire model. Lossless cavities may retain energy.</p><button id="applyBC" class="wide primary">Apply domain</button>`)
 $('bc').value=project.boundary||'open'
 click('applyBC',()=>{let d=clone(project);d.boundary=$('bc').value;d.clearance=val('pad');d.fields=$('far').checked&&d.boundary==='open';set(d);$('modal').close()})
})
click('stock',()=>{
 const mats=[['FR-4',4.4,.02,1.6],['RT 5880',2.2,.0009,1.575],['RT 5870',2.33,.0012,1.575],['RO4003C',3.55,.0027,.813],['Alumina',9.8,.0002,.635],['Air spacer',1.0006,0,3],['PTFE',2.1,.0002,1],['Polyimide',3.4,.008,.125],['Quartz glass',3.78,.0002,.5],['Flexible PET',3.2,.015,.2]]
 modal('Nominal substrate presets','<p>Approximate values for screening. Rebuild the selected family with these parameters. Check the actual laminate data at your frequency.</p>'+mats.map(([n,e,l,h],i)=>'<button class="wide" id="mat'+i+'">'+n+' · εr '+e+' · tan δ '+l+' · '+h+' mm</button>').join(''))
 mats.forEach(([n,e,l,h],i)=>click('mat'+i,()=>{$('er').value=e;$('h').value=h;let d=model(val('family'),...settings());for(let o of d.objects)if(o.er>1)o.loss=l;if(!d.objects.some(o=>o.er>1))throw Error('Choose a substrate-based family first');d.recipe.loss=l;set(d);$('modal').close()}))
})
click('recipe',()=>{
 let r=project.recipe;if(!r)throw Error('Build a template first')
 let keys=['frequencyGHz','epsilon','thicknessMM','count','rows']
 modal('Rebuild from parameters','<p>Replaces manual edits with the generated geometry.</p>'+keys.map(k=>'<label>'+k+'<input type="number" id="rp'+k+'" value="'+Number(r[k])+'"></label>').join('')+'<button class="wide primary" id="regenerate">Rebuild</button>')
 click('regenerate',()=>{const d=model(r.index,...keys.map(k=>val('rp'+k)));if(r.loss!=null){d.recipe.loss=r.loss;for(const o of d.objects)if(o.er>1)o.loss=r.loss}set(d);$('modal').close()})
})
click('patternCAD',()=>{
 if(!project.objects[selected])throw Error('Select a part')
 modal('Repeat selected part','<div class="pair"><label>Axis<select id="axis"><option>X</option><option>Y</option><option>Z</option></select></label><label>Copies<input type="number" value="1" id="copies"></label></div><label>Pitch in mm<input type="number" id="dist" value="15"></label><button id="repeat">Linear array</button> <button id="reflect">Mirror about origin</button>')
 for(const id of ['repeat','reflect'])click(id,()=>{let d=clone(project),a=$('axis').selectedIndex,n=id==='reflect'?1:val('copies');if(!Number.isInteger(n)||n<1||n>64)throw Error('Choose 1–64 copies')
 for(let i=1;i<=n;i++){let o=clone(d.objects[selected]);o.name+=' · '+i;move(o,(x,j)=>j!==a?x:id==='reflect'?-x:x+i*val('dist'));if(o.type==='polygon'&&a===2&&id==='reflect')o.z-=o.h||0;d.objects.push(o)}set(d,d.objects.length-1);$('modal').close()})
})
const feeds13=document.createElement('button')
feeds13.textContent='Feed setup';feeds13.className='wide';feeds13.id='feedSetup';panel.prepend(feeds13)
click('feedSetup',()=>{
 const d=clone(project),ports=d.objects.filter(o=>o.type==='port')
 if(!ports.length)throw Error('Add a feed across a metal gap first.')
 modal('Feed setup','<p>Single gap uses the two marker endpoints. Paired returns mirror the first terminal across the second. Place the first terminal on the outer metal and the second on the center strip. Two equal loads share the reference impedance.</p>'+ports.map((o,i)=>'<label>Port '+(i+1)+' · '+esc(o.name)+'<select id="return'+i+'"><option value="one">Single lumped gap</option><option value="pair" '+(o.symmetric?'selected':'')+'>Two symmetric return gaps</option></select></label><label>DC continuity<select id="dcPath'+i+'"><option value="unknown">Check and warn if connected</option><option value="isolated" '+(o.dcReturn===false?'selected':'')+'>Must be isolated</option><option value="return" '+(o.dcReturn===true?'selected':'')+'>Intentional return around gap</option></select></label>').join('')+'<p>Choose intentional return only for a known conductive route around the gap. Metal bridging the drive axis still fails. Ideal excitation only. Verify the physical feed and matching network separately.</p><button class="primary wide" id="acceptFeed">Check contacts and apply</button><p id="feedMsg"></p>')
 $('acceptFeed').onclick=async()=>{
 const status=$('feedMsg'),button=$('acceptFeed'),rev=revision
 button.disabled=true;status.textContent='Checking conductor connections…'
 try{
  ports.forEach((o,i)=>{if($('return'+i).value==='pair')o.symmetric=true;else delete o.symmetric
   const dc=$('dcPath'+i).value
   if(dc==='unknown')delete o.dcReturn
   else o.dcReturn=dc==='return'
   if(o.symmetric&&o.dcReturn)throw Error('Symmetric gaps require an isolated center conductor.')
  })
  const {report}=await api('verify',d)
  if(report.errors.length)throw Error(report.errors.join(' '))
  if(revision!==rev||!button.isConnected||!$('modal').open)return
  set(d,0,true,false);$('modal').close();notify('Feed geometry checked. Run a new sweep to evaluate the impedance.')
 }catch(e){status.textContent=e.message}finally{button.disabled=false}
 }
})
click('ledger',async()=>{
 let items=await api('history')
 modal('Local run archive',items.map((r,i)=>'<button class="wide" id="past'+i+'">'+esc(r[1]||'Project')+' · '+esc(r[0])+' · '+esc(r[2])+'</button>').join('')||'No runs yet')
 items.forEach(([id],i)=>click('past'+i,async()=>{result=checkResult(await api('recall',{id}));set(result.project);plot();$('modal').close()}))
})
let study=null
function meshStudyLine(x){
 const value=(v,n)=>Number.isFinite(v)?v.toFixed(n):'—'
 return x.res+' c/λ  ·  '+(x.nodes?x.nodes.toLocaleString()+' nodes  ·  ':'')+value(x.f,4)+' GHz  ·  '+value(x.db,2)+' dB min'+(x.decayed==null?'':x.decayed?'  ·  Decay reached':'  ·  Decay unconfirmed')+'\nCenter '+value(x.center,2)+' dB  ·  Worst '+value(x.worst,2)+' dB  ·  ΔS '+value(x.delta,4)+'  ·  Sweep change '+value(x.drift,2)+' dB'
}
function levelReport(){
 if(!study)return
 const rows=study.rows
 $('levels').textContent=rows.map(meshStudyLine).join('\n')+'\n'+study.note
}
click('refine',async()=>{
 if(running||portBatch||tuning||study?.active)throw Error('Solver busy')
 const d=clone(project),r=d.res
 if(!d.wireStudy&&r>60)throw Error('Begin at ≤60 cells/λ')
 study={d,active:true,levels:d.wireStudy?[60,70,80]:[...new Set([r,Math.ceil(1.35*r),Math.ceil(1.75*r),Math.ceil(2.2*r),Math.ceil(2.7*r)].map(v=>Math.min(90,v)))].slice(0,d.passes||3),rows:[],note:'Comparing driven minima…'}
 await continueStudy()
})
async function continueStudy(run){
 if(!study?.active)return
 let s=study
 if(JSON.stringify(project)!==JSON.stringify(s.d)){s.active=false;s.note='Stopped after project edit';levelReport();return}
 if(run){
 const previous=s.prev;let delta=s.prev?Math.max(...run.rows.flatMap((row,i)=>row.slice(3).map((q,k)=>Math.hypot(q[0]-s.prev[i][k+3][0],q[1]-s.prev[i][k+3][1])))):null;s.prev=run.rows;let j=run.project.active+2,low=run.rows.reduce((a,b)=>a[j][2]<b[j][2]?a:b)
 const drift=previous?Math.max(...run.rows.map((r,i)=>Math.abs(r[j][2]-previous[i][j][2]))):null
 s.rows.push({delta,drift,nodes:run.info.cells,decayed:run.quality?.decayed,worst:Math.max(...run.rows.map(row=>row[j][2])),id:run.folder,res:run.project.res,f:low[0],db:low[j][2],center:run.rows[50][j][2]})
 if(run.warnings.length||low===run.rows[0]||low===run.rows.at(-1)){s.note='Unresolved · warnings or band-edge minimum';s.active=false}
 }
 if(s.rows.length>=3&&s.active){
  const [a,b]=s.rows.slice(-2),ok=b.drift<1&&a.decayed&&b.decayed&&Math.abs(a.center-b.center)<.5&&Math.abs(a.f/b.f-1)<.005&&Math.abs(a.db-b.db)<.5&&b.delta<(s.d.deltaS||.02)
  if(ok||s.rows.length>=s.levels.length){s.note=ok?'Stable last pair · driven column':'Not converged';s.active=false}
 }
 levelReport()
 if(!s.active){result.study={rows:s.rows,note:s.note,deltaS:s.d.deltaS||.02};try{result.study=await api('study',{id:result.folder,study:result.study});s.note=result.study.note;s.rows=result.study.rows;levelReport();if(JSON.stringify(project)===JSON.stringify(s.d))set(result.project,0,false,false);plot()}catch(e){result.study=null;s.note='Study could not be verified · '+e.message;levelReport()}return}
 try{let d={...s.d,res:s.levels[s.rows.length]};meshInfo(await api('run',d));running=true;await poll()}catch(e){s.active=false;s.note=e.message;levelReport()}
}
click('radiation',()=>{
 let a=result?.radiation
 if(!a)throw Error('Enable capture under Domain, then Run 3D in open air.')
 modal('Native fields · experimental',`<p>${esc(result.project.name)} · ${+result.project.freq} GHz · peak ${a.dBi.toFixed(2)} dBi · realized ${a.gain.toFixed(2)} dBi · radiation efficiency ${(100*a.efficiency).toFixed(3)}% · axial ratio at peak ${a.axial.toFixed(1)} dB · θ HPBW ${a.width==null?'no half-power crossing':a.width+'°'}${a.principal?' · φ 0° / 90° cuts '+a.principal.map(w=>w==null?'no crossing':w+'°').join(' / '):''}</p><p>5° sampling. Verify mesh convergence. Efficiency above 100% indicates numerical error.</p><select id="fieldMode"><option>3D field magnitude · drag to rotate</option><option>φ 0° / 90° cuts</option><option>XZ electric magnitude</option><option>XZ total current density</option><option>Phase animation · dominant E component</option></select><canvas id="map" width="620" height="430" style="width:100%;background:#091622"></canvas><p>Normalized power · grid slices −60 to 0 dB · phase animation uses signed, contrast-enhanced phasors</p>`)
 let canvas=$('map'),ctx=canvas.getContext('2d'),rot=.4,incline=.4
 function render(){
 ctx.clearRect(0,0,620,430);let mode=$('fieldMode').selectedIndex
 if(mode===0){
   const vert=(i,j)=>{
    const theta=j*Math.PI/36,phi=i*Math.PI/36+rot,u=a.pattern[i][j],r=185*Math.sqrt(u),x=r*Math.sin(theta)*Math.cos(phi),y=r*Math.sin(theta)*Math.sin(phi),z=r*Math.cos(theta)
    return [310+x,216-z*Math.cos(incline)+y*Math.sin(incline),y*Math.cos(incline)+z*Math.sin(incline),u]
   }
   ctx.strokeStyle='#274063';ctx.lineWidth=1
   for(const r of [50,100,150,185]){ctx.beginPath();ctx.ellipse(310,216,r,r*Math.max(.02,Math.abs(Math.sin(incline))),0,0,Math.PI*2);ctx.stroke()}
   const faces=[]
   for(let i=0;i<72;i++)for(let j=0;j<36;j++){
    const q=[vert(i,j),vert(i+1,j),vert(i+1,j+1),vert(i,j+1)]
    faces.push([q.reduce((t,v)=>t+v[2],0)/4,q,q.reduce((t,v)=>t+v[3],0)/4])
   }
   ctx.lineWidth=.5
   for(const [z,q,v] of faces.sort((a,b)=>a[0]-b[0])){
    ctx.fillStyle='hsl('+(242-208*v)+' 88% '+(41+z*.07)+'%)'
    ctx.strokeStyle='#10244866';ctx.beginPath();q.forEach(pt=>ctx.lineTo(pt[0],pt[1]));ctx.closePath();ctx.fill();ctx.stroke()
   }
   ctx.fillStyle='#c4ddff';ctx.font='12px monospace';ctx.fillText('NORMALIZED |E|',18,26)
   for(let i=0;i<=130;i++){ctx.fillStyle='hsl('+(242-208*i/130)+' 88% 50%)';ctx.fillRect(18+i,391,1,6)}
   ctx.fillStyle='#c4ddff';ctx.fillText('0               1',18,413);ctx.fillText('Z',307,18)
   return
  }
  if(mode===4){
  if(!a.phase){ctx.fillStyle='white';ctx.fillText('Re-run with field capture for phase data',30,50);return}
  const t=performance.now()*.0025,m=a.phase
  m.re.forEach((r,y)=>r.forEach((v,x)=>{
   const q=v*Math.cos(t)-m.im[y][x]*Math.sin(t)
   ctx.fillStyle='hsl('+(q>0?18:210)+' 95% '+(6+72*Math.pow(Math.abs(q),.27))+'%)'
   ctx.fillRect(x*620/r.length,y*430/m.re.length,620/r.length+1,430/m.re.length+1)
  }))
  ctx.fillStyle='white';ctx.font='14px monospace';ctx.fillText('E'+m.axis+'   ·   '+Math.floor((t*180/Math.PI)%360)+'°',16,24)
  if($('modal').open&&canvas.isConnected&&$('fieldMode').selectedIndex===4)requestAnimationFrame(render)
  return
 }
 if(mode>1){let arr=mode===2?a.electric:a.current;arr.forEach((r,y)=>r.forEach((v,x)=>{ctx.fillStyle='hsl('+Math.min(240,-4*v)+' 87% 54%)';ctx.fillRect(x*620/r.length,y*430/arr.length,620/r.length+1,430/arr.length+1)}));return}
 for(let i=0;i<72;i+=mode?18:1){ctx.beginPath();ctx.strokeStyle=mode?(i%36?'#ffae68':'#54e9cd'):'hsla('+(160+i)+',80%,65%,.6)'
 a.pattern[i].forEach((v,j)=>{let t=j*Math.PI/36,p=i*Math.PI/36+rot,r=190*v;ctx.lineTo(310+r*Math.sin(t)*(mode?(i>=36?-1:1):Math.cos(p)),215-r*(Math.cos(t)*.91+(!mode?.35*Math.sin(t)*Math.sin(p):0)))})
 ctx.stroke()}
 }
 canvas.onpointermove=e=>{if(e.buttons){rot+=e.movementX*.015;incline=Math.max(-1.5,Math.min(1.5,incline+e.movementY*.01));render()}};$('fieldMode').onchange=render;render()
})


/* BUTTER */
if(online)poll();else $('backend').textContent='Offline CAD · use Launch.cmd for 3D solver';
rebuild();
const solidButton=document.createElement('button')
solidButton.id='kernel';solidButton.className='wide';solidButton.textContent='Solid workshop · STEP'
$('brushes').before(solidButton)
click('kernel',()=>{
 const demo={pitch:1,operations:[{shape:'box',size:[28,18,3]},{shape:'cylinder',radius:4,height:8,offset:[0,0,-4],op:'cut'}]}
 modal('Solid workshop · CadQuery',`<p>Data recipe in mm · exact STEP export · approximate material strips for openEMS. Narrow features can disappear. Check the preview after insertion.</p><label>Load STEP up to 1 MB<input type="file" id="stepin" accept=".step,.stp"></label><textarea id="ops" rows="12" style="font:12px Consolas,monospace"></textarea><button id="compileSolid" class="wide primary">Build solid</button><p id="kernelInfo"></p><div class="pair"><button id="exactStep" disabled>Export STEP</button><button id="insert" disabled>Insert body</button></div>`)
 const editor=$('ops');editor.value=JSON.stringify(project.solidRecipe||demo,null,2)
 editor.insertAdjacentHTML('beforebegin','<label>Variables · mm and GHz<textarea rows="2" id="solidVars" placeholder="L = 2 cm"></textarea></label><p>Reference a variable in numeric feature fields with &quot;=L/2&quot;. Build again after changes.</p>')
 $('solidVars').value=project.solidRecipe?.variables||''
 editor.insertAdjacentHTML('afterend','<div class="pair"><label>Body εᵣ · 0 PEC<input id="solidEr" type="number" value="0" min="0" step="any"></label><label>Loss tangent<input id="solidLoss" type="number" value="0" min="0" step="any"></label></div><label>Saved bodies<select id="bodyHistory"><option value="">New copy</option></select></label><p>Choose an existing body to rebuild and replace all its strips. This discards individual edits to those strips. STEP imports must be reattached.</p>')
 const bodies=project.bodies||[]
 for(const [i,b] of bodies.entries())$('bodyHistory').add(new Option('Body '+(i+1)+' · '+b.spec.operations.length+' operations',String(i)))
 let input,output,spec,buildToken=0
 $('bodyHistory').onchange=()=>{
  const k=$('bodyHistory').value
  outdated();input=undefined
  if(!k)return
  const b=bodies[Number(k)]
  editor.value=JSON.stringify(b.spec,null,2);$('solidVars').value=b.spec.variables||''
  $('solidEr').value=b.er;$('solidLoss').value=b.loss
 }
 editor.rows=6
 editor.insertAdjacentHTML('beforebegin','<div class="pair"><label>Feature<select id="opKind">'+['box','cylinder','profile','revolve','sweep','sphere','cone','torus','prism','ellipse','loft','sketch','fillet','chamfer','shell','split','translate','rotate','scale','mirror','array','radial','copies'].map(x=>'<option>'+x+'</option>').join('')+'</select></label><label>Combine<select id="opType"><option>union</option><option>cut</option><option>intersect</option></select></label></div><div id="argBoxes" class="pair"></div><div class="triple"><button id="firstOp">New body</button><button id="moreOp">Add feature</button><button id="undoOp">Undo feature</button></div><p>Recipe · mm</p>')
 const defaults={sphere:{radius:4},cone:{base:5,tip:2,height:6},torus:{major:6,minor:1.5},prism:{sides:6,diameter:12,height:4},ellipse:{radii:[7,4],height:3},loft:{sections:[[0,[[-3,-2],[3,-2],[3,2],[-3,2]]],[6,[[-6,-5],[6,-5],[6,5],[-6,5]]]],ruled:true},sketch:{start:[0,0],path:[['line',6,0],['arc',[8,3],[6,6]],['spline',[4,5],[0,6]]],height:2},chamfer:{length:.4},shell:{face:'>Z',thickness:-.5},split:{z:0,top:true},translate:{vector:[2,0,0]},rotate:{start:[0,0,0],end:[0,0,1],angle:30},scale:{factor:1.2},radial:{start:[0,0,0],end:[0,0,1],count:4},copies:{offsets:[[30,0,0],[0,24,0]]},box:{size:[28,18,3]},cylinder:{radius:4,height:8},profile:{points:[[0,0],[12,0],[10,8],[0,6]],height:2},revolve:{points:[[3,0],[7,0],[7,2],[3,2]],angle:360},sweep:{points:[[0,0],[0,6],[4,10]],radius:1},fillet:{radius:.5},mirror:{plane:'YZ',union:true},array:{count:3,pitch:[36,0,0]}}
 function form(){
  const k=$('opKind').value
  $('firstOp').disabled=['fillet','mirror','array','chamfer','shell','split','translate','rotate','scale','radial','copies'].includes(k)
  $('argBoxes').innerHTML=Object.entries({...defaults[k],...($('firstOp').disabled?{}:{offset:[0,0,0]})}).map(([n,v])=>'<label>'+n+'<input data-k="'+n+'" value="'+esc(JSON.stringify(v))+'"></label>').join('')
 }
 $('opKind').onchange=form;form()
 const outdated=()=>{buildToken++;$('tetra').disabled=$('insert').disabled=$('exactStep').disabled=true;$('kernelInfo').textContent='Rebuild after changes'}
 $('solidVars').oninput=editor.oninput=outdated
 for(const id of ['firstOp','moreOp','undoOp'])click(id,()=>{
  try{
   let a=JSON.parse(editor.value)
   if(id==='undoOp')a.operations.pop()
   else{
    const item={shape:$('opKind').value,op:$('opType').value}
    for(const el of $('argBoxes').querySelectorAll('input'))item[el.dataset.k]=JSON.parse(el.value)
    if(id==='firstOp')a.operations=[]
    a.operations.push(item)
   }
   editor.value=JSON.stringify(a,null,2);editor.scrollTop=editor.scrollHeight;outdated()
  }catch(e){$('kernelInfo').textContent=e.message}
 })
 $('stepin').onchange=async()=>{let file=$('stepin').files[0];if(!file||file.size>1000000){$('kernelInfo').textContent='Choose a STEP file up to 1 MB';return}
 const reader=new FileReader();reader.onload=()=>{input=reader.result.split(',')[1];outdated();editor.value=JSON.stringify({pitch:1,operations:[{shape:'step'}]},null,2)};reader.readAsDataURL(file)}
 $('exactStep').parentNode.insertAdjacentHTML('afterend','<button class="wide" id="tetra" disabled>Tetrahedralize STEP · Gmsh</button>')
 click('tetra',async()=>{await computeModes({case:'step',step:output.step,mm:spec.pitch})})
 click('compileSolid',async()=>{
 try{$('kernelInfo').textContent='Building with CadQuery…';$('tetra').disabled=$('insert').disabled=$('exactStep').disabled=true;const token=++buildToken;spec=JSON.parse(editor.value);spec.variables=$('solidVars').value;const built=await api('solid',{...spec,step:input});if(token!==buildToken||!editor.isConnected)return;output=built;$('kernelInfo').textContent=output.volume.toFixed(2)+' mm³ · '+output.objects.length+' strips · volume difference '+(100*(output.stripVolume/output.volume-1)).toFixed(2)+'% · inspect small gaps';$('tetra').disabled=$('insert').disabled=$('exactStep').disabled=false}
 catch(e){$('kernelInfo').textContent=e.message}})
 click('exactStep',()=>save('solid.step',Uint8Array.from(atob(output.step),c=>c.charCodeAt(0))))
 click('insert',()=>{const d=clone(project),er=val('solidEr'),loss=val('solidLoss'),k=$('bodyHistory').value
 if(!(er===0||er>=1)||loss<0||loss>2||(!er&&loss)){ $('kernelInfo').textContent='Use 0 for PEC without loss or εᵣ ≥ 1 and loss tangent 0–2.';return }
 d.bodies=d.bodies||[]
 const i=k===''?d.bodies.length:Number(k)
 const id=k===''?crypto.randomUUID():d.bodies[i].id
 d.objects=d.objects.filter(o=>o.bodyId!==id)
 d.objects.push(...output.objects.map(o=>({...o,bodyId:id,er,loss})))
 d.bodies[i]={id,spec,er,loss};d.solidRecipe=spec;set(d,d.objects.length-1);$('modal').close()})
})
const researchButton=document.createElement('button')
researchButton.className='wide';researchButton.id='research';researchButton.textContent='Research · local Qwen'
$('guided').append(researchButton)
click('research',()=>{
 const brief=$('prompt').value,match=brief.match(/(\d+(?:\.\d+)?)\s*(GHz|MHz)/i)
 modal('Research & design','<label>Design brief · stays on this computer<textarea rows="3" id="brief" maxlength="1500"></textarea></label><label>Design frequency · GHz<input id="rfGHz" type="number" step="any"></label><h3>01 &nbsp; Find a reference · optional</h3><p>Search sends only these keywords to Europe PMC. Reading sends the article ID to NCBI or Europe PMC.</p><div class="row"><input id="keywords" placeholder="Antenna keywords" maxlength="160"><button id="lookup">Search online</button></div><div id="papers"></div><div id="passages" style="max-height:190px;overflow:auto"></div><h3>02 &nbsp; Adapt geometry</h3><p>Select dimensions from a paper or add your own. Specify layers, feeds, limits and what to change. Figures are not digitized.</p><textarea id="notes" maxlength="2000" rows="4" placeholder="Reference dimensions and desired changes"></textarea><p id="origin"></p><button id="compose" class="primary wide">Draft custom parts · local Qwen</button><p id="researchState" role="status"></p><p>No template required. Review all assumptions and run Verify before simulation.</p><button id="offlineTune" class="wide">Tune current project offline</button>')
 $('brief').value=brief;$('rfGHz').value=match?Number(match[1])/(match[2].toLowerCase()==='mhz'?1000:1):project.freq
 $('keywords').value=brief.replace(/\b(?:create|make|design|an?|on|at|for|the|with|rogers|dual[- ]polarized|balanced)\b|\d+(?:\.\d+)?\s*[gm]hz|\bro\d+\w*/ig,' ').trim().replace(/\s+/g,' ')
 const state=$('researchState'),notes=$('notes'),papers=$('papers'),passages=$('passages'),refs=new Set()
 let busy=false
 function task(id,fn){const b=$(id);b.onclick=async()=>{if(busy)return;busy=true;b.disabled=true;const t=Date.now(),tick=()=>state.textContent=(id==='compose'?'Drafting locally · up to 8 minutes':'Retrieving literature')+' · '+Math.round((Date.now()-t)/1000)+' s';tick();const timer=setInterval(tick,1000)
 try{const msg=await fn();state.textContent=msg||''}catch(e){state.textContent=e.message+' · Check inputs or retry. Your project is unchanged.'}finally{clearInterval(timer);busy=false;b.disabled=false}}}
 task('lookup',async()=>{
  papers.replaceChildren();passages.replaceChildren()
  const rows=await api('literature',{query:$('keywords').value})
  if(!state.isConnected)return
  if(!rows.length)return 'No open articles found. Try fewer keywords.'
  papers.innerHTML='<select id="paper" style="width:100%">'+rows.map((r,i)=>'<option value="'+i+'">'+esc(r.title)+'</option>').join('')+'</select><p id="paperTitle"></p><button id="readPaper">Extract dimensions</button>'
  const choose=()=>{const r=rows[val('paper')];passages.replaceChildren();$('paperTitle').innerHTML='<a target="_blank" rel="noopener noreferrer" href="https://pmc.ncbi.nlm.nih.gov/articles/'+r.id+'/">'+esc(r.title)+'</a>'}
  $('paper').onchange=choose;choose()
  task('readPaper',async()=>{
   const r=rows[val('paper')],sections=await api('literature',{id:r.id})
   if(!state.isConnected||r!==rows[val('paper')])return
   passages.replaceChildren()
   for(const s of sections){
    const p=document.createElement('p'),b=document.createElement('button');p.textContent=s;b.textContent='Use excerpt'
    b.onclick=()=>{if(notes.value.length+s.length+1>2000){state.textContent='Shorten the notes first (2,000 characters maximum).';return}
     notes.value+='\n'+s;refs.add(r.id);$('origin').textContent='Selected sources · '+[...refs].join(', ')}
    passages.append(p,b)
   }
   return sections.length?'Check the original paper for units and layout.':'No relevant text. Enter dimensions manually.'
  })
  return rows.length+' articles found'
 })
 task('compose',async()=>{
  $('repairDraft')?.remove()
  const data={freq:val('rfGHz'),prompt:$('brief').value,notes:notes.value}
  if(!data.prompt.trim()||!data.freq)throw Error('Enter a brief and frequency')
  let a
  try{a=await api('researchDraft',data)}catch(e){
   if(state.isConnected&&/port|feed|intersect|gap/i.test(e.message)){
    state.insertAdjacentHTML('afterend','<button id="repairDraft">Retry with checker feedback</button>')
    const fix=$('repairDraft')
    fix.onclick=()=>{notes.value=(notes.value+'\nCorrect this prior draft error: '+e.message+'. Check every feed endpoint and gap.').slice(-2000);fix.remove();$('compose').click()}
   }
   throw e
  }
  if(!state.isConnected||!$('modal').open)return
  if(data.prompt!==$('brief').value||data.notes!==notes.value||data.freq!==val('rfGHz'))return 'Inputs changed. Request an updated draft.'
  validate(a.project)
  a.project.research={...data,sources:[...refs],assumptions:a.assumptions}
  reviewAi(a.project,'Review custom geometry · unsimulated')
  const p=document.createElement('p');p.textContent='Model assumptions · '+a.assumptions+' '+a.warnings.join(' ');$('body').prepend(p)
 })
 click('offlineTune',()=>{$('modal').close();$('tune').click()})
})


// One model context across Studio, drawing, native CAD and analysis.
const ownedByStudio=()=>location.protocol==='http:'&&location.hostname==='127.0.0.1'
window.butterNavigate=async(view,key,doc)=>{
 window.studioReturn?.()
 if($('modal').open)$('modal').close()
 if(view==='snapshot'){
  $('freeCAD').click()
  const pick=$('fcPick')
  for(let i=0;i<80&&!Array.from(pick.options).some(o=>o.value===key);i++)await new Promise(r=>setTimeout(r,100))
  if(pick.isConnected&&Array.from(pick.options).some(o=>o.value===key)){transferDoc={name:doc,key};pick.value=key;pick.onchange();$('fcConvert').click()}
  return
 }
 if(view==='expert')$('expert').click()
 else{$('general').click();$('prompt').scrollIntoView({block:'center'});$('prompt').focus()}
}
let cadLink=null,transferDoc=null
function rememberCAD(d,doc){
 if(doc&&doc.key===d.freeCAD?.snapshot)cadLink={shape:JSON.stringify(d.objects),name:doc.name}
}
async function openCAD(copy=false){
 const b=$('nativeTab'),c=$('toCAD')
 if(b.disabled||c.disabled)return
 b.disabled=c.disabled=true;b.textContent='Opening…'
 try{
  if(!ownedByStudio())throw Error('Use the ButterflAI desktop shortcut for integrated CAD.')
  const shape=JSON.stringify(project.objects)
  if(!project.objects.length){await api('native',{mode:'cad'});return}
  if(!copy&&cadLink?.shape===shape){
   const x=await api('native',{mode:'cad',project:{document:cadLink.name}})
   if(!x.missing)return
  }
  if(project.objects.length>64){
   if(copy)throw Error('The solver mesh exceeds 64 parts. Resume CAD from Snapshots.')
   await api('native',{mode:'cad'})
   return
  }
  const a=await api('native',{mode:'build',project})
  cadLink={shape,name:a.document}
 }finally{b.disabled=c.disabled=false;b.textContent='CAD'}
}
click('nativeTab',()=>openCAD())
click('toCAD',()=>openCAD(true))
click('analytical',()=>{
 const d=project,lambda=299.792458/d.freq
 const materials=[...new Set(d.objects.filter(o=>o.er>1).map(o=>o.er))]
 const reflected=result&&JSON.stringify(result.project)===JSON.stringify(d)?result:null
 const ports=d.objects.filter(o=>o.type==='port')
 const metrics=[['Free-space λ',lambda.toFixed(3)+' mm'],['Center',d.freq+' GHz'],['Reference',d.z0+' Ω'],['Excitations',ports.length]]
 modal('Analytical lab · '+d.name,'<div class="labMetrics">'+metrics.map(([k,v])=>'<div><small>'+k+'</small><strong>'+v+'</strong></div>').join('')+'</div><h3>Active geometry</h3><p>'+d.objects.length+' objects · '+esc(d.boundary==='closed'?'PEC enclosure':'Open domain')+'</p>'+
  materials.map(er=>'<p>εᵣ '+er+' · bulk wavelength '+(lambda/Math.sqrt(er)).toFixed(3)+' mm</p>').join('')+
  ports.map((p,i)=>'<p>Port '+(i+1)+' · '+esc(p.name)+' · '+Math.hypot(...p.a.map((x,j)=>x-p.b[j])).toFixed(4)+' mm gap</p>').join('')+
  '<div class="pair"><button id="labVerify">Verify geometry</button><button id="labReports">Solver reports</button></div><h3>Reference calculations</h3><p>Independent analytical estimates at the project frequency. These do not describe the current geometry.</p><div class="pair"><select id="referenceKind"><option value="dipole">Thin wire dipole</option><option value="patch">Inset patch</option><option value="array">Isolated array element</option></select><button id="labExport">Export reference S1P</button></div><p id="referenceReading"></p><canvas width="740" height="190" style="width:100%" id="referenceSweep"></canvas><button id="transfer" class="wide">Use reference geometry as new project</button>')
 const kind=$('referenceKind');let p
 function calculate(){
  try{
   p=RF.synth({kind:kind.value,freq:d.freq,z0:d.z0})
   const a=RF.analyze(p)
   $('referenceReading').textContent='Estimated resonance '+a.f0.toFixed(4)+' GHz · S11 at center '+a.targetS11.toFixed(2)+' dB'
   const g=$('referenceSweep').getContext('2d');g.fillStyle='#091425';g.fillRect(0,0,740,190);g.strokeStyle='#324a61';g.fillStyle='#a8c2d8';g.font='14px monospace'
   for(let i=0;i<4;i++){g.fillText(-10*i+' dB',0,20+i*42);g.fillRect(65,16+i*42,650,1)}
   g.strokeStyle='#60edd0';g.lineWidth=3;g.beginPath()
   a.curve.forEach((r,i)=>{let db=20*Math.log10(Math.max(.001,Math.hypot(r.gr,r.gi)));g.lineTo(65+i*650/(a.curve.length-1),16-4.2*Math.max(-34,db))});g.stroke()
   g.fillText(a.curve[0].f.toFixed(3)+' GHz',65,181);g.fillText(a.curve.at(-1).f.toFixed(3)+' GHz',610,181)
  }catch(e){p=null;$('referenceReading').textContent=e.message}
 }
 kind.onchange=calculate;calculate()
 click('labExport',()=>{if(p)save('Reference.s1p',RF.touchstone(p))})
 click('transfer',()=>{if(p){referenceToProject(p);$('modal').close()}})
 click('labVerify',()=>{$('modal').close();$('verify').click()})
 click('labReports',()=>{$('modal').close();reports()})
})
const designer=$('designNow'),briefInput=$('prompt'),answer=$('designerAnswer')
briefInput.oninput=()=>{
 const pair=briefInput.value.match(/(\d*\.?\d+)\s*(ghz|mhz)?\s*(?:-|–|—|to)\s*(\d*\.?\d+)\s*(ghz|mhz)\b/i)
 if(pair&&$('bandLo')){
   const GHz=(value,unit)=>Number(value)/(unit.toLowerCase()==='mhz'?1000:1)
   const lo=GHz(pair[1],pair[2]||pair[4]),hi=GHz(pair[3],pair[4])
   $('bandLo').value=lo;$('bandHi').value=hi;$('designGHz').value=(lo+hi)/2
   $('sweepChoice').open=true;$('bandLo').dataset.auto='1';return
 }
 if($('bandLo')?.dataset.auto){$('bandLo').value='';$('bandHi').value='';delete $('bandLo').dataset.auto}

 const m=briefInput.value.match(/(\d+(?:\.\d+)?)\s*(GHz|MHz)\b/i)
 if(m)$('designGHz').value=Number(m[1])/(m[2].toLowerCase()==='mhz'?1000:1)
}
designer.onclick=async()=>{
 const prompt=briefInput.value.trim(),freq=val('designGHz')
 if(running||study?.active||portBatch||tuning){answer.textContent='Finish the active job before starting a new design.';return}
 if(prompt.length<3||!freq){answer.textContent='Describe the geometry and enter a center frequency.';return}
 const start=Date.now(),rev=revision,provider=$('provider').value
 $('connections').disabled=$('providerCheck').disabled=$('provider').disabled=designer.disabled=true
 const update=()=>{let n=Math.floor((Date.now()-start)/1000);answer.textContent=(provider==='blueprint'?'Building geometry':n<4?'Sending brief to '+$('provider').selectedOptions[0].textContent:n<45?'Waiting for a checked geometry draft':'Still working · large designs can take several minutes')+' · '+n+' s'}
 update();const tick=setInterval(update,1000)
 try{
  const band=$('bandLo').value||$('bandHi').value?[+$('bandLo').value,+$('bandHi').value]:null
  if(provider!=='blueprint'&&band&&!(band[0]>0&&band[1]>band[0]))throw Error('Enter both band edges in increasing order.')
  if(provider!=='blueprint'){
    for(const key of ['autoSize','bandLo','bandHi'])$(key).disabled=true
  }
  const data=await api(provider==='blueprint'?'blueprint':'designer',{prompt,freq,provider,band,...(provider==='blueprint'?{}:window.prepareDraft())})
  if(prompt!==briefInput.value.trim()||freq!==val('designGHz')||revision!==rev){answer.textContent='Request or model changed. Submit again to review.';return}
  const draft=data.project
  validate(draft)
  if(provider==='blueprint'||!draft.objects.some(o=>o.type==='port')){showProposal(data);return}
  clearInterval(tick)
  answer.textContent='Building '+draft.objects.length+' parts and checking the feed with openEMS…'
  const {report,info}=await api('verify',draft)
  if(prompt!==briefInput.value.trim()||freq!==val('designGHz')||revision!==rev||running||study?.active||portBatch||tuning){answer.textContent='Workspace changed. Open Last draft to review the new geometry.';return}
  if(report.errors.length){answer.textContent='Model needs changes before simulation. '+report.errors.join(' ');showProposal(data);return}
  set(draft,0,true,false)
  const message=document.createElement('div')
  message.style.cssText='margin:8px 0;border-left:3px solid #357af6;padding:8px 10px;background:#eaf2ff;color:#122d54;border-radius:5px;line-height:1.45'
  message.textContent=data.route+' · '+provider+' · '+draft.objects.length+' parts · '+info.cells.toLocaleString()+' nodes · '+(data.dimensions||[]).length+' free dimensions.'
  const more=document.createElement('details'),summary=document.createElement('summary'),body=document.createElement('div')
  summary.textContent='Design assumptions and mesh checks'
  body.textContent=[data.assumptions,...new Set([...data.warnings,...report.warnings,...info.warnings])].join(' ')
  more.append(summary,body)
  const status=document.createElement('div'),reportBox=document.createElement('pre')
  status.id='sizeStatus';reportBox.id='sizeReport';reportBox.hidden=true;reportBox.style.whiteSpace='pre-wrap'
  answer.replaceChildren(message,status,reportBox,more)
  await initialSize(data,report)
  notify(tuning?.sizing?'Checking suggested dimensions with openEMS. Use Stop to cancel.':'Geometry and feed checked. Review the design before use.')
 }catch(e){answer.textContent=e.message+(provider!=='blueprint'&&!window.prepareDraft().repair&&/Design stopped.*(metal|port|gap|geometry|wire|radius)/i.test(e.message)?' Enable one repair in Settings and try again.':'')}
 finally{clearInterval(tick);for(const key of ['autoSize','bandLo','bandHi'])$(key).disabled=false;$('connections').disabled=$('providerCheck').disabled=$('provider').disabled=designer.disabled=false}
}


function showProposal(data){
  const d=data.project;validate(d)
  answer.textContent='Draft ready · '+d.objects.length+' parts'
  if(!d.objects.some(o=>o.type==='port'))jsonEditor(d,'Review geometry · '+d.name)
  else reviewAi(d,'Review design · '+d.name)
  $('json').hidden=true
  const text=document.createElement('div')
  text.innerHTML='<h3>'+d.freq+' GHz  /  '+d.objects.filter(o=>o.type==='port').length+' ports  /  '+data.grid.toLocaleString()+' nodes</h3><p>'+esc(data.assumptions)+'</p><p>'+esc(data.warnings.join(' '))+'</p><button id="showData">Inspect design JSON</button>'
  $('body').prepend(text)
  const view=document.createElement('div')
  view.style.cssText='height:210px;background:#081522;border:1px solid #304666;border-radius:9px;overflow:hidden'
  text.prepend(view)
  if($('verifyDraft')){
   const button=$('confirm'),progress=$('invalid')
   button.textContent='Open in 3D workspace'
   view.after(button,progress)
   progress.setAttribute('role','status')
   button.style.cssText='margin-top:12px;min-height:44px'
   const hint=document.createElement('p')
   hint.textContent='Drag to orbit. Scroll to zoom. Open the design to edit or run a simulation.'
   progress.after(hint)
   $('verifyDraft').textContent='Recheck with openEMS'
   $('verifyDraft').click()
  }
  const preview=new T.Scene(),parts=new T.Group()
  d.objects.forEach((o,i)=>parts.add(object3D(o,i,d.freq)))
  preview.add(parts,sun.clone(),side.clone(),new T.HemisphereLight(0xeeeeff,0xa6bddd,1.65))
  const bounds=new T.Box3().setFromObject(parts),focus=bounds.getCenter(new T.Vector3()),size=bounds.getSize(new T.Vector3()).length()||1
  const w=view.clientWidth||550,h=210,k=size*.55
  const cam=new T.OrthographicCamera(-k*w/h,k*w/h,k,-k,.00001,size*10)
  cam.up.set(0,0,1);cam.position.copy(focus).addScaledVector(new T.Vector3(1,-1,.85),size*2);cam.lookAt(focus)
  const r=new T.WebGLRenderer({alpha:true,antialias:true})
  r.setSize(w,h);view.append(r.domElement)
  const controls=new OrbitControls(cam,r.domElement);controls.target.copy(focus)
  controls.addEventListener('change',()=>r.render(preview,cam));controls.update();r.render(preview,cam)
  const cleanup=()=>{controls.dispose();dispose(parts);r.dispose();r.forceContextLoss();view.remove()}
  $('modal').addEventListener('close',cleanup,{once:true})
  $('json').addEventListener('input',()=>view.hidden=true,{once:true})
  click('showData',()=>{$('json').hidden=!$('json').hidden})

}
click('providerCheck',async()=>{
 answer.textContent='Checking sign-in and local models…'
 try{
  const result=await api('providers')
  answer.textContent=(result.chatgpt?'ChatGPT signed in':'Check Codex sign-in')+' · '+(result.api?'API configured':'No API key')+' · '+(result.local===null?'Ollama idle or unavailable':result.local.join(', ')||'No local models installed')
 }catch(e){answer.textContent=e.message}
})
click('lastDraft',async()=>{
 try{showProposal(await api('lastDraft'))}
 catch(e){answer.textContent=e.message}
})



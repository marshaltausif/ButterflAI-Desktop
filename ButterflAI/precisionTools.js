// Exact segment entry and planar shapes
$('aids').insertAdjacentHTML('beforeend','<div class="pair"><label>Length · mm<input id="exactLength" type="number" step="any" min="0" value="10"></label><label>Angle · °<input id="exactAngle" type="number" step="any" value="90"></label></div><button class="wide" id="extend">Add exact segment</button>')
$('aids').insertAdjacentHTML('beforeend','<div hidden id="rectDims"><div class="pair"><label><span id="rectU"></span><input type="number" step="any" value="20" id="rectX"></label><label><span id="rectV"></span><input type="number" step="any" value="10" id="rectY"></label></div><label><span id="rectW"></span><input type="number" step="any" value="5" min="0" id="rectDepth"></label><button id="sizeRect" class="wide primary">Build from first corner</button><small>Click one corner, then use these sizes or pick the opposite corner.</small></div>')
$('rectDepth').oninput=()=>$('height').value=$('rectDepth').value
$('height').addEventListener('input',()=>$('rectDepth').value=$('height').value)
click('sizeRect',()=>{
 if(!['box','sheet'].includes(brush)||path.length!==1)throw Error('Click a first corner on the work plane.')
 const dx=val('rectX'),dy=val('rectY')
 if(!dx||!dy)throw Error('Both in-plane sizes must be nonzero.')
 path.push([+(path[0][0]+dx).toFixed(7),+(path[0][1]+dy).toFixed(7)])
 try{finish()}catch(e){path.pop();throw e}
})
click('extend',()=>{
 if(!['polygon','wire','line'].includes(brush)||!path.length)throw Error('Pick a starting point with Line, Wire path or Polygon first.')
 let len=val('exactLength'),r=val('exactAngle')*Math.PI/180
 if(!(len>0)||!Number.isFinite(r))throw Error('Enter a positive length and angle')
 let a=path.at(-1),v=[Math.cos(r),Math.sin(r)].map((u,i)=>+(a[i]+u*len).toFixed(7))
 if(v.every((x,i)=>x===a[i]))throw Error('Segment too small')
 path.push(v);if(brush==='line'){try{finish()}catch(e){path.pop();throw e}return}preview(path);$('tip').textContent='Endpoint · '+v.join(', ')+' mm'
})
$('brushes').insertAdjacentHTML('afterend','<div class="pair"><button id="disk">+ Disk / ring</button><button id="stack">+ Board stack</button></div>')
click('disk',()=>{
 modal('Circular profile · XY','<p>Enter the center and radii in mm. Set inner radius to zero for a filled disk. A ring uses separate metal sectors.</p><div class="pair">'+[['cx','Center X',0],['cy','Center Y',0],['dz','Elevation',val('plane')],['outerR','Outer radius',10],['innerR','Inner radius',0],['pieces','Segments',32]].map(([id,label,v])=>'<label>'+label+'<input id="'+id+'" type="number" value="'+v+'"></label>').join('')+'</div><button id="circleCreate" class="primary wide">Add PEC sheet</button>')
 click('circleCreate',()=>{
 let d=clone(project),n=val('pieces'),r=val('outerR'),a=val('innerR')
 if(a<0||a>=r||n<8||n>128||!Number.isInteger(n))throw Error('Check radii and use 8–128 segments')
 let point=(i,b)=>[+(val('cx')+b*Math.cos(2*Math.PI*(i%n)/n)).toFixed(7),+(val('cy')+b*Math.sin(2*Math.PI*(i%n)/n)).toFixed(7)]
 let add=pts=>d.objects.push({name:a?'Ring sector':'Disk',type:'polygon',er:0,z:val('dz'),h:0,pts})
 if(a)for(let i=0;i<n;i++)add([point(i,a),point(i,r),point(i+1,r),point(i+1,a)])
 else add(Array.from({length:n},(_,i)=>point(i,r)))
 delete d.recipe;set(d,d.objects.length-1);$('modal').close()
 })
})
click('stack',()=>{
 modal('Multilayer board · XY','<p>Centered at X=Y=0. Enter one dielectric per line, bottom to top. Nominal values only. Ground is optional. Draw traces and ports separately.</p><div class="triple"><label>Width mm<input type="number" id="boardW" value="60"></label><label>Length mm<input type="number" id="boardL" value="40"></label><label>Base Z mm<input type="number" id="baseZ" value="0"></label></div><label>Name, thickness mm, εr, loss tangent<textarea id="layers" rows="6">FR4, 1.6, 4.4, 0.02\nPTFE, 0.5, 2.1, 0.0002</textarea></label><label><input id="gnd" style="width:auto" type="checkbox" checked> PEC ground on bottom</label><button id="makeStack" class="wide primary">Insert below existing objects</button>')
 click('makeStack',()=>{
 let d=clone(project),layers=[],w=val('boardW')/2,l=val('boardL')/2,z=val('baseZ')
 if(!(w>0&&l>0))throw Error('Check board dimensions')
 for(let row of $('layers').value.trim().split('\n')){
 let [name,...data]=row.split(',').map(x=>x.trim()),[h,er,loss]=data.map(Number)
 if(!name||data.length!==3||data.includes('')||!(h>0&&er>=1&&er<=100&&loss>=0&&loss<=1))throw Error('Check layer '+row)
 let top=+(z+h).toFixed(7)
 layers.push({type:'box',name,er,loss,a:[-w,-l,z],b:[w,l,top]});z=top
 }
 let z0=val('baseZ')
 if($('gnd').checked)layers.push({name:'Ground',type:'box',er:0,a:[-w,-l,z0],b:[w,l,z0]})
 d.objects.unshift(...layers);delete d.recipe;set(d);$('planeAxis').selectedIndex=0;$('plane').value=z;$('modal').close();notify('XY sketch plane moved to top at '+z+' mm')
 })
})

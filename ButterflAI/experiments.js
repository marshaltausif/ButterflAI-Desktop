click('guide',()=>{
 modal('Solver studies',`<select id="case"><option value="cavity">Closed PEC cavity · 3D FEM + FDTD</option><option value="guide">Rectangular waveguide · TE10</option><option value="line">Microstrip · shunt stub + through</option></select><div id="modeArgs"></div><p id="hintMode"></p><button id="runMode" class="primary wide">Run study</button>`)
 function setup(){
  let k=$('case').value
  const inputs=k==='cavity'?[['a','Width',40],['b','Height',30],['length','Length',18]]:k==='guide'?[['a','Width',22.86],['b','Height',10.16],['length','Length',80],['GHz','Center GHz',10]]:[['width','Strip width',3],['height','Substrate h',1.6],['er','εr',4.4],['length','Line length',90],['stub','Stub length',15],['GHz','Center GHz',2.45]]
  $('modeArgs').innerHTML='<div class="triple">'+inputs.map(([key,title,value])=>'<label>'+title+'<input type="number" data-var="'+key+'" value="'+value+'"></label>').join('')+'</div>'
  $('hintMode').textContent='Dimensions in mm. '+(k==='cavity'?'Empty rectangular cavity. Compare the TM110 eigenfrequency against a time-domain pulse and an analytical reference.':k==='guide'?'Two native TE10 ports. FEM solves the transverse cutoff. Choose a single-mode band.':'Two native microstrip ports. Compare the loaded line with a separate through simulation at 50 Ω.')
 }
 $('case').onchange=setup;setup()
 click('runMode',()=>{let d={case:$('case').value};$('modeArgs').querySelectorAll('input').forEach(el=>d[el.dataset.var]=+el.value);return computeModes(d)})
})
async function computeModes(d){
 if(running)throw Error('Wait for the antenna solve to finish')
 modal('Solving locally','<p id="working">Preparing '+esc(d.case)+' study…</p><progress style="width:100%"></progress>')
 let start=performance.now()
 let timer=setInterval(()=>{if($('working'))$('working').textContent='Running '+d.case+' study · '+Math.round((performance.now()-start)/1000)+' s'},1000)
 try{
 const r=await api('experiment',d)
 const line=d.case==='line',step=d.case==='step'
 let html=''
 if(r.rows){
  html+='<table><tr><th>Elements</th><th>FEM · GHz</th><th>Error vs theory</th></tr>'+r.rows.map(([n,f,e])=>'<tr><td>'+n+'</td><td>'+f.toFixed(5)+'</td><td>'+e.toFixed(3)+'%</td></tr>').join('')+'</table>'
  html+='<p>Analytical '+(r.fdtd?'resonance':'cutoff')+' · '+r.reference.toFixed(5)+' GHz</p>'
 }
 if(r.fdtd)html+='<p class="panelText">FDTD spectral peak · '+r.fdtd.toFixed(5)+' GHz &nbsp; / &nbsp; FEM difference '+(100*Math.abs(r.rows.at(-1)[1]/r.fdtd-1)).toFixed(2)+'%</p><p>Lossless cavity. Fixed time window, '+Math.round(r.cycles)+' observed cycles. Persistent energy is expected.</p>'
 if(Array.isArray(r.samples))html+='<p class="panelText">At '+d.GHz+' GHz &nbsp; / &nbsp; S11 '+r.reflection.toFixed(2)+' dB &nbsp; / &nbsp; S21 '+r.transmission.toFixed(3)+' dB</p><p>'+(line?'S21 relative to through · '+r.normalized.toFixed(3)+' dB. This ratio does not remove all mismatch.':'Phase-slope ratio to TE10 theory · '+r.phaseSlopeRatio.toFixed(4))+'</p><button class="wide" id="modalCSV">Export complex responses · CSV</button>'
 if(r.points)html+='<canvas id="triangles" width="1000" height="480"></canvas><p>'+r.elements.toLocaleString()+(r.type==='TE10'?' triangles · transverse section':' tetrahedra · boundary triangles shown')+' · drag to rotate</p><button class="wide" id="saveMsh">Download Gmsh volume / section</button>'
 modal(r.type+' · '+(step?'solid mesh':'study results'),html+'<p>Saved in studies / '+esc(r.folder)+'</p>')
 if(Array.isArray(r.samples))click('modalCSV',()=>save('response.csv',['GHz,S11_r,S11_i,S21_r,S21_i'+(line?',through_r,through_i,ratio_r,ratio_i':''),...r.samples.map(a=>a.join(','))].join('\n')))
 if(r.points){
  click('saveMsh',()=>save('mesh.msh',Uint8Array.from(atob(r.msh),c=>c.charCodeAt(0))))
  const cv=$('triangles'),p=cv.getContext('2d'),pts=r.points.map(vec),box=new T.Box3().setFromPoints(pts),mid=box.getCenter(new T.Vector3()),size=box.getSize(new T.Vector3()).length()
  let yaw=r.type==='TE10'?0:.6,tilt=r.type==='TE10'?0:-.55
  function paint(){
   p.clearRect(0,0,1000,480)
   const verts=pts.map(q=>q.clone().sub(mid).applyEuler(new T.Euler(tilt,yaw,0)).multiplyScalar(460/size))
   const tris=r.triangles.map(t=>t.map(i=>verts[i])).sort((a,b)=>a[0].z+a[1].z+a[2].z-b[0].z-b[1].z-b[2].z)
   p.lineWidth=1.2;p.strokeStyle='#76caff'
   for(const t of tris){p.beginPath();t.forEach(v=>p.lineTo(500+v.x,240-v.y));p.closePath();p.fillStyle='hsl(219,55%,'+(24+t[0].z*.06)+'%)';p.fill();p.stroke()}
  }
  cv.onpointermove=e=>{if(e.buttons){yaw+=e.movementX*.013;tilt+=e.movementY*.013;paint()}};paint()
 }
 }finally{clearInterval(timer)}
}



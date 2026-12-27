$('advanced').insertAdjacentHTML('beforeend','<button class="wide" id="femStart">Driven FEM · experiment</button>')
$('aids').insertAdjacentHTML('afterend','<label>Expected PEC groups (optional)<input id="pecGoal" type="number" min="0" step="1" placeholder="Inspect only"></label>')
function syncGoal(){$('pecGoal').value=project.expectedPEC??''}
syncGoal()
$('pecGoal').onchange=()=>{
 let d=clone(project),n=val('pecGoal')
 if($('pecGoal').value==='')delete d.expectedPEC
 else if(!Number.isInteger(n)||n<0){syncGoal();notify('Enter a nonnegative integer');return}
 else d.expectedPEC=n
 set(d,selected,false)
}
click('femStart',()=>{
 if(running||brush)throw Error('Finish sketching and wait for the current run.')
 let d=clone(project)
 modal('Driven FEM · experimental', '<p>'+esc(d.name)+' · '+Number(d.freq)+' GHz · single lumped feed</p><p>PEC sheets and dielectric boxes only. Uses Gmsh tetrahedra, first-order edge elements and a line-current feed. The open boundary uses first-order absorption. The closed boundary uses a PEC enclosure. Center frequency only. This independent research solver has not demonstrated agreement with openEMS.</p><div class="pair"><label>Finest nominal elements / λ<select id="femN"><option>8</option><option selected>10</option><option>12</option></select></label><label>Air margin / λ<input type="number" step=".01" min=".2" max=".5" id="femAir" value=".28"></label></div><button id="femGo" class="primary wide">Check & solve three grids</button><div id="femRows"></div>')
 $('femAir').disabled=d.boundary==='closed'
 click('femGo',async()=>{
  let node=$('femRows'),btn=$('femGo')
  btn.disabled=true
  try{
   node.textContent='Checking assignments and meshing the current design. Closing this dialog leaves the study running.'
   let r=await api('driven',{project:d,density:val('femN'),clearance:val('femAir')})
   if(!node.isConnected)return
   let text=r.stable?'Center samples stable under these checks · independent validation required':'Unresolved · mesh or boundary sensitivity'
   node.innerHTML='<h2>'+text+'</h2><table id="studyTable"><tr><th>λ / h</th><th>Air / λ</th><th>Tets</th><th>R Ω</th><th>X Ω</th><th>S11 dB</th><th>|ΔS|</th></tr>'+r.rows.map(x=>'<tr>'+[x.density,d.boundary==='closed'?'PEC':x.clearance.toFixed(2),x.tets,x.R.toFixed(2),x.X.toFixed(2),x.db.toFixed(2),x.delta?.toFixed(4)??'—'].map(s=>'<td>'+s+'</td>').join('')+'</tr>').join('')+'</table><p>Threshold 0.02 on complex reflection between successive rows. The extra open-air run changes boundary distance and remeshes. A low linear residual alone does not establish mesh convergence.</p><p>Project, solver logs and .msh files in studies/'+esc(r.folder)+'</p><button id="saveFem">Export study JSON</button>'
   click('saveFem',()=>save('driven-fem.json',JSON.stringify({project:d,...r})))
  }catch(e){node.textContent=e.message}finally{btn.disabled=false}
 })
})

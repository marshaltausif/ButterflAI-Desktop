function reports(network){
 if(!Array.isArray(network))network=networkIndex.get(result)||null
 if(!result){modal('No results loaded','<p>Run 3D or choose a saved simulation.</p><button id="saved">Run history</button>');click('saved',()=>$('ledger').click());return}
 const {rows,project:d,warnings,radiation}=result,j=d.active+2
 const reflection=r=>Math.hypot(...r[j].slice(0,2))
 const plots=[
 ['S'+d.active+d.active+' · dB',r=>r[j][2]],
 ['VSWR',r=>reflection(r)<1?(1+reflection(r))/(1-reflection(r)):NaN],
 ['Resistance · Ω',r=>r[1]],['Reactance · Ω',r=>r[2]],
 ['Phase · °',r=>Math.atan2(r[j][1],r[j][0])*180/Math.PI],
 ['Smith · Γ',r=>r[j][0]]]
 const columns=network||[result]
 for(const col of columns){
  const src=col.project.active
  for(let i=3;i<col.rows[0].length;i++){
   const name='S'+(i-2)+','+src
   const samples=col.rows.map(r=>r[i])
   const mag=k=>Math.hypot(samples[k][0],samples[k][1])
   const phase=k=>Math.atan2(samples[k][1],samples[k][0])
   const delay=k=>{
    const a=Math.max(0,k-1),b=Math.min(samples.length-1,k+1)
    let delta=0
    for(let u=a;u<b;u++){
     if(Math.min(mag(u),mag(u+1))<1e-6)return NaN
     const x=phase(u+1)-phase(u)
     delta+=Math.atan2(Math.sin(x),Math.cos(x))
    }
    return -delta/(2*Math.PI*(rows[b][0]-rows[a][0]))
   }
   if(i!==j||src!==d.active)plots.push([name+' · dB',(_,k)=>samples[k][2]])
   plots.push([name+' · magnitude',(_,k)=>mag(k)],[name+' · phase °',(_,k)=>phase(k)*180/Math.PI],[name+' · real',(_,k)=>samples[k][0]],[name+' · imaginary',(_,k)=>samples[k][1]],[name+' · group delay ns',(_,k)=>delay(k)])
   if(i-2===src)plots.push(['Port '+src+' · VSWR',(_,k)=>mag(k)<1?(1+mag(k))/(1-mag(k)):NaN],['Port '+src+' · return loss dB',(_,k)=>-samples[k][2]],['Port '+src+' · R Ω',(_,k)=>col.rows[k][1]],['Port '+src+' · X Ω',(_,k)=>col.rows[k][2]])
  }
 }
 const min=rows.reduce((a,b)=>a[j][2]<b[j][2]?a:b)
 modal('Reports · '+d.name,'<p>'+esc(result.folder||'Imported')+' · '+Number(d.res)+' cells / λ · '+Number(d.steps)+' step cap · drive '+Number(d.active)+'</p>'+'<p>'+esc(JSON.stringify(d)===JSON.stringify(project)?'Current design':'Saved design · differs from editor')+' · Center '+rows[50][0].toFixed(4)+' GHz · '+rows[50][j][2].toFixed(2)+' dB · Minimum '+min[j][2].toFixed(2)+' dB at '+min[0].toFixed(4)+' GHz</p><p style="color:#ffc685">'+esc(warnings.join(' ')+' '+responseSummary(result))+'</p><div class="row"><select id="metric">'+plots.map(([s])=>'<option>'+s+'</option>').join('')+'</select><button id="farReport">'+(radiation?'Fields & gain':'Capture setup')+'</button></div><canvas style="width:100%;background:#081222" width="940" height="440" id="sweep"></canvas><p id="readSweep"></p><small>'+(radiation?'Captured at center frequency.':'No radiation data in this result. Enable Fields + gain in open air and run again.')+' VSWR omitted for |Γ| ≥ 1. Smith chart uses drive reflection normalized to '+Number(d.z0)+' Ω.</small>')
 click('farReport',()=>$(radiation?'radiation':'domain').click())
 $('body').insertAdjacentHTML('beforeend','<p>S labels show receiver, drive. Delay uses sampled phase differences and can alias near nulls. Undefined samples are blank.</p><button id="rfTable">Export traces · CSV</button>')
 click('rfTable',()=>{
  const metrics=plots.filter((_,i)=>i!==5)
  const csv=['GHz,'+metrics.map(([s])=>'"'+s+'"').join(',')]
  rows.forEach((r,k)=>csv.push([r[0],...metrics.map(([,fn])=>{const v=fn(r,k);return Number.isFinite(v)?v:''})].join(',')))
  save('ButterflAI-network.csv',csv.join('\n'))
 })
 const c=$('sweep'),g=c.getContext('2d')
 function paint(){
 let k=$('metric').selectedIndex,[label,fn]=plots[k],v=rows.map(fn),valid=v.filter(Number.isFinite),low=valid.length?Math.min(...valid):0,hi=valid.length?Math.max(...valid):1
 if(low===hi){low-=1;hi+=1}
 g.clearRect(0,0,940,440);g.font='18px monospace';g.fillStyle='#bccde5';g.strokeStyle='#344b6a'
 function circle(x,y,r){g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.stroke()}
 if(k===5){
 g.save();circle(470,220,200);g.clip()
 for(let a of [.2,.5,1,2,5]){circle(470+200*a/(1+a),220,200/(1+a));for(let sign of [-1,1])circle(670,220+sign*200/a,200/a)}
 g.fillRect(270,220,400,1);g.restore()
 }else{
 for(let l=0;l<=5;l++){let x=98+157*l,y=30+70*l;g.fillText((hi-(hi-low)*l/5).toPrecision(4),4,y+6);g.fillText(rows[l*20][0].toFixed(3),x-25,414);g.beginPath();g.moveTo(98,y);g.lineTo(883,y);g.moveTo(x,30);g.lineTo(x,380);g.stroke()}
 g.fillText('GHz',898,414)
 }
 let pts=rows.map((r,i)=>k===5?[470+200*r[j][0],220-200*r[j][1]]:[98+7.85*i,30+350*(hi-v[i])/(hi-low)])
 g.beginPath();let pen=false
 pts.forEach(([x,y],i)=>{if(!Number.isFinite(y)){pen=false;return}if(pen&&((k!==4&&!label.includes("phase"))||Math.abs(v[i]-v[i-1])<180))g.lineTo(x,y);else g.moveTo(x,y);pen=true})
 g.strokeStyle='#6aebd0';g.lineWidth=3;g.stroke();g.lineWidth=1
 function read(i){$('readSweep').textContent=rows[i][0].toFixed(4)+' GHz · '+label+'   '+(k===5?rows[i][j].slice(0,2).map(x=>x.toFixed(4)).join(', j '):Number.isFinite(v[i])?v[i].toFixed(4):'undefined')}
 read(50);c.onpointermove=e=>{let x=e.offsetX*940/c.clientWidth,y=e.offsetY*440/c.clientHeight,at=0,dist=Infinity;pts.forEach(([a,b],i)=>{let h=Math.hypot(x-a,k===5?y-b:0);if(h<dist){at=i;dist=h}});read(at)}
 }
 $('metric').onchange=paint;paint()
 if(columns.length===rows[0].length-3){
  $('body').insertAdjacentHTML('beforeend','<button class="wide" id="impMatrix">Calculate Z and Y matrices</button><p id="passive"></p>')
  const btn=$('impMatrix'),note=$('passive'),menu=$('metric')
  btn.onclick=async()=>{
   btn.disabled=true;note.textContent='Processing complex network…'
   try{
    const s=rows.map((r,k)=>columns.map((_,i)=>columns.map(col=>col.rows[k][3+i].slice(0,2))))
    const a=await api('network',{s,ghz:rows.map(r=>r[0]),z0:d.z0})
    if(!note.isConnected)return
    const n=plots.length
    for(const key of ['z','y'])for(let i=0;i<columns.length;i++)for(let j=0;j<columns.length;j++)for(let q=0;q<2;q++){
     const label=key.toUpperCase()+(i+1)+','+(j+1)+(q?' · imaginary ':' · real ')+(key==='z'?'Ω':'S')
     plots.push([label,(_,k)=>a[key][k][i][j][q]]);menu.add(new Option(label))
    }
    menu.selectedIndex=n;paint()
    note.textContent=a.version+' · peak singular value '+a.peak.toFixed(5)+(a.peak>1.00001?' · passivity violation':'')+(a.reciprocity==null?' · one port, reciprocity N/A':' · max |Sij − Sji| '+a.reciprocity.toPrecision(4))+(a.condition>1e8?' · ill-conditioned conversion, inspect Z and Y':'')
   }catch(e){note.textContent=e.message;btn.disabled=false}
  }
 }
}

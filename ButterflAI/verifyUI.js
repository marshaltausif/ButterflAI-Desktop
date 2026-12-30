function visualCheck(v,d){
 const feeds=d.objects.filter(x=>x.type==='port')
 for(const o of feeds.slice())if(o.symmetric)feeds.push({a:o.b,b:o.b.map((x,i)=>2*x-o.a[i])})
 const table=v.feeds.map(f=>'<tr><td>'+f.port+'</td><td>'+f.gap.toPrecision(4)+' mm</td><td>'+f.components.map(x=>x?'PEC '+x:'unconfirmed').join(' ↔ ')+'</td></tr>').join('')
 $('body').insertAdjacentHTML('afterbegin','<div id="physical"><div><canvas width="800" height="440" id="edgeMap" style="width:100%;background:#070f1d;cursor:grab;touch-action:none"></canvas><small>Drag to orbit · wheel zoom · double-click to reset · gold = feed · blue = native PEC edges · showing 1 in '+v.stride+'</small></div><div><h3>OPENEMS · PREPROCESSOR</h3><b>'+v.edges.toLocaleString()+' edges · '+v.components+' PEC groups</b><table style="width:100%;text-align:left"><tr><th>Port</th><th>Gap</th><th>Contacts</th></tr>'+table+'</table><p>Groups describe mesh connectivity. Separate conductors and intentional return paths can be valid.</p><small>Input '+esc(v.hash.slice(0,12))+'</small></div></div>')
 const c=$('edgeMap'),g=c.getContext('2d'),segments=v.preview,all=segments.flat().concat(feeds.flatMap(o=>[o.a,o.b]))
 let lo=[0,1,2].map(k=>Math.min(...all.map(p=>p[k]))),hi=lo.map((_,k)=>Math.max(...all.map(p=>p[k]))),mid=lo.map((a,i)=>(a+hi[i])/2)
 let zoom=1,theta=-.3,tilt=.45
 function drawEdges(){
 const scale=zoom*370/(Math.hypot(...hi.map((x,i)=>x-lo[i]))||1)
 const projectPoint=p=>{
 let [x,y,z]=p.map((x,i)=>(x-mid[i])*scale),s=Math.sin(theta),t=Math.cos(theta)
 return [400+x*t-y*s,220-(x*s+y*t)*Math.cos(tilt)+z*Math.sin(tilt)]
 }
 g.clearRect(0,0,800,440);g.lineWidth=1.5;g.strokeStyle='#69baff';g.beginPath()
 for(let [a,b] of segments){g.moveTo(...projectPoint(a));g.lineTo(...projectPoint(b))}
 g.stroke();g.strokeStyle=g.fillStyle='#ffba51';g.lineWidth=4
 for(let o of feeds){let a=projectPoint(o.a),b=projectPoint(o.b);g.beginPath();g.moveTo(...a);g.lineTo(...b);g.stroke();for(let p of [a,b]){g.beginPath();g.arc(...p,5,0,2*Math.PI);g.fill()}}
 }
 c.onpointermove=e=>{if(e.buttons){theta+=e.movementX*.012;tilt+=e.movementY*.012;drawEdges()}}
 c.onwheel=e=>{e.preventDefault();zoom=Math.min(40,Math.max(.4,zoom*Math.exp(-.002*e.deltaY)));drawEdges()}
 c.ondblclick=()=>{zoom=1;theta=-.3;tilt=.45;drawEdges()};drawEdges()
}

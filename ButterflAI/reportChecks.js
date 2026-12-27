function responseSummary(r){
 const j=2+r.project.active,rows=r.rows,at=rows[50][j][2],pct=100*10**(at/10)
 let lines=['Reflected at center '+pct.toFixed(1)+'% of incident power.']
 if(!r.info?.verification)lines.push('Archived result without a native connectivity record. Reverify before use.')
 else lines.push(r.info.verification.components+' native PEC groups. '+r.info.verification.warnings.join(' '))
 if(r.radiation?.efficiency>1)lines.push('Computed radiation efficiency exceeds unity. Recheck integration and mesh.')
 if(at>-10)lines.push('Center misses the −10 dB screening target.')
 else{
 let a=50,b=50
 while(a>0&&rows[a-1][j][2]<=-10)a--
 while(b<100&&rows[b+1][j][2]<=-10)b++
 lines.push('Sampled ≤ −10 dB around center: '+rows[a][0].toFixed(4)+' to '+rows[b][0].toFixed(4)+' GHz'+((a===0||b===100)?' (sweep edge reached).':'.'))
 }
 let low=rows.reduce((a,b)=>a[j][2]<b[j][2]?a:b)
 if(low===rows[0]||low===rows[100])lines.push('Minimum lies at the sweep boundary. Widen the span.')
 if(!r.study)lines.push('Single result. Mesh convergence not established here.')
 return lines.join(' ')
}

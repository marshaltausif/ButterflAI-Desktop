// Run the same bounded local sizing experiment for all model providers.
function sizeStatus(text){
 $('tuneLog').textContent=text
 const n=$('sizeStatus');if(n)n.textContent=text
}
async function sizeStep(r){
 const t=tuning
 try{
  if(revision!==t.rev)throw Error('Model changed. Your edit was retained.')
  if(r){
   if(r.warnings.length||!r.quality?.decayed)throw Error('Solver warnings or incomplete time decay. Review the run.')
   if(r.info.verification.components!==t.components)throw Error('The conductor count changed with the mesh.')
   const j=r.project.active+2, score=t.wide?Math.max(...r.rows.map(q=>q[j][2])):r.rows[50][j][2]
   t.records.push({run:r,score,index:t.index})
  }
  const n=t.records.length
  if(n===t.variants.length){
   const best=t.records.reduce((a,b)=>b.score<a.score?b:a)
   t.winner=best.index
  }
  if(n>=t.variants.length&&(!t.winner||n===t.variants.length+4)){
   let choice=t.records[0].run,won=false,note='No lower reflection in the sampled dimensions. Original retained.'
   if(t.winner){
    const m=t.variants.length
    const verify=async list=>api('study',{id:list.at(-1).run.folder,study:{rows:list.map(o=>({id:o.run.folder})),deltaS:t.d.deltaS||.02}})
    const a=[t.records[0],t.records[m],t.records[m+2]],b=[t.records[t.winner],t.records[m+1],t.records[m+3]]
    const sa=await verify(a),sb=await verify(b)
    won=sa.stable&&sb.stable&&b.every((v,i)=>v.score<a[i].score)
    choice=(won?b:a)[2].run;choice.study=won?sb:sa;choice=await api('recall',{id:choice.folder})
    note=won?'Lower reflection on all three grids. Finer-grid checks passed.':'Improvement unconfirmed. Original retained. '+[sa,sb].filter(s=>!s.stable).map(s=>s.note).join(' / ')
   }
   if(tuning!==t||revision!==t.rev)throw Error('Workspace changed. Keeping the current model.')
   tuning=null;running=false;result=choice;set(choice.project,0,false,false);meshInfo(choice.info)
   const refl=choice.rows.map(q=>q[choice.project.active+2][2])
   const achieved=t.wide?Math.max(...refl):refl[50]
   sizeStatus(note+' '+(t.wide?'Worst sampled reflection':'Center reflection')+' '+achieved.toFixed(2)+' dB. '+(achieved>-10?'Misses −10 dB by '+(achieved+10).toFixed(2)+' dB.':'Below the −10 dB reference at the evaluated frequency points.'))
   const panel=$('sizeReport')
   if(panel){
    panel.hidden=false
    panel.textContent=(t.wide?'Worst reflection across band':'Center reflection')+' · dB\n'+t.records.map(item=>'#'+(item.index+1)+'  '+item.run.project.res+' cells/λ   '+item.score.toFixed(2)+' dB').join('\n')+'\nVariables · mm or relative factor\n'+(choice.project.construction?.variables.map(v=>v.id+' = '+v.value+' '+v.unit).join('\n')||choice.project.variables||'')
   }
   notify(note);return
  }
  const verify=n>=t.variants.length,idx=n-t.variants.length
  t.index=verify?(idx%2?t.winner:0):n
  const d=clone(t.variants[t.index]);if(verify)d.res=Math.ceil(d.res*(idx<2?1.45:1.95))
  sizeStatus((verify?'Rechecking':'Sizing')+' · '+(n+1)+' / up to '+(t.variants.length+4)+' · '+d.res+' cells/λ · '+(t.wide?'worst in band':'center match'))
  running=true;meshInfo(await api('run',d));await poll()
 }catch(e){tuning=null;running=false;sizeStatus('Sizing stopped. '+e.message);notify(e.message)}
}
async function initialSize(data,report){
 const keys=data.dimensions||[]
 if(!$('autoSize').checked||!keys.length||data.project.objects.filter(o=>o.type==='port').length!==1){
  sizeStatus(data.sizingNote||(!keys.length?'No free dimensions.':$('autoSize').checked?'Multiport model. Check each excitation with Full matrix.':'Sizing off. Select Design variables to adjust.'));return
 }
 const t=tuning={sizing:true,d:clone(project),components:report.components,rev:revision,variants:[clone(project)],records:[],wide:data.wide}
 try{
  const samples=keys.length>1&&keys.length<=6?[keys,...keys.map(k=>[k])]:[keys]
  const seen=new Set([JSON.stringify(project.objects)])
  for(const sample of samples)for(const sign of [-1,1]){
   const factors=Object.fromEntries(sample.map(key=>[key,1+sign*.08]))
   if(tuning!==t||revision!==t.rev)throw Error('Sizing cancelled or model changed.')
   let d
   try{d=await api('size',{project:t.d,factors})}catch(e){
    if(/No change within|misses metal|intersects metal/.test(e.message))continue
    throw e
   }
   const signature=JSON.stringify(d.objects)
   if(seen.has(signature))continue
   seen.add(signature)
   const {report:check}=await api('verify',d)
   if(!check.errors.length&&check.components===t.components)t.variants.push(d)
  }
  if(t.variants.length<2)throw Error('No alternative passed mesh and feed checks.')
  if(tuning!==t||revision!==t.rev)return
  await sizeStep()
 }catch(e){tuning=null;sizeStatus('Sizing paused. '+e.message)}
}


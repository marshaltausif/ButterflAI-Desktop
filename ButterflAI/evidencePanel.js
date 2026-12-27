// A catalogue entry is a design recipe. Its most recent run is separate evidence.
async function catalogueEvidence(){
 const saved=await api('history')
 const rows=catalog.slice(0,17).map((name,i)=>{
   const r=saved.find(([id,n])=>n===name)
   return '<tr><td>'+esc(name)+'</td><td>'+(r?esc(r[0]):'—')+'</td><td>'+(r?r[2]==='review'?'⚠ Review':'Recorded':'No record')+'</td><td>'+(r?'<button id="evidence'+i+'">Plot</button>':'')+'</td></tr>'
 })
 modal('Template audit · latest local records','<p>Latest exact name match in the last 80 saved results. Dimensions may differ. Inspect the project and mesh before comparing. A recorded solve does not certify convergence.</p><table id="studyTable"><thead><tr><th>Family</th><th>Run folder</th><th>Solver</th><th>Data</th></tr></thead><tbody>'+rows.join('')+'</tbody></table>')
 catalog.slice(0,17).forEach((n,i)=>{
 const r=saved.find(([id,name])=>name===n)
 if(r)click('evidence'+i,async()=>{result=checkResult(await api('recall',{id:r[0]}));plot();reports()})
 })
}
$('tabs').insertAdjacentHTML('beforeend','<button id="audit" title="Template run evidence">Audit</button>')
click('audit',catalogueEvidence)
const symbols={Blank:'＋',Dimensions:'↔',Substrates:'▤','Solid / STEP':'⬡','Move / rotate':'⟳',Array:'⠿',XYZ:'⌖',Wire:'╱',Box:'□',Polygon:'⬠',Cylinder:'◉',Port:'↦','Disk / ring':'◎',Board:'▤',Finish:'✓',Cancel:'×',Domain:'▣','Grid settings':'⚙','Inspect grid':'▦',Refine:'⊞',Matrix:'▥','Modes & lines':'∿',Reports:'∿','Fields & gain':'◉','Run history':'◷',Rank:'≡',Studies:'▤',Import:'↓'}
function icons(){for(let b of $('toolsLine').children)b.dataset.sign=symbols[b.textContent]||'◇'}
new MutationObserver(icons).observe($('toolsLine'),{childList:true})
icons()

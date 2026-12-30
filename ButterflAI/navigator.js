// Model explorer with explicit navigation for both workspaces
const browserPanel=document.createElement('section')
browserPanel.id='explore'
$('guided').before(browserPanel)
browserPanel.innerHTML='<div class="row"><button id="pickDesign">Library</button><button id="openParts">Model tree</button><button id="openDetails">Properties</button></div><div id="advanced" hidden><h3>SPECIALIST · FULL WAVE</h3><div class="pair"><button id="checkMesh">Verify</button><button id="checkPorts">Matrix</button><button id="checkResults">Reports</button><button id="checkCases">Audit</button></div><p>Use full-wave tools on your active geometry.</p></div>'
click('pickDesign',()=>{
 const groups=[['Wire & directional',[0,4,5,6,7,9,10,15,16]],['Printed & broadband',[1,2,3,8,11]],['Arrays & aperture',[12,13,14]]]
 modal('Design library · 17 families','<p>Choose a family, edit its dimensions in the generator and select Generate geometry to replace your model. Or use CAD for a custom design.</p><input type="search" placeholder="Find a family…" id="filterDesign">'+groups.map(([name,ids])=>'<section><h3>'+name+'</h3><div class="pair">'+ids.map(i=>'<button class="modelChoice" id="familyChoice'+i+'">'+esc(catalog[i])+'</button>').join('')+'</div></section>').join(''))
 $('filterDesign').oninput=()=>document.querySelectorAll('.modelChoice').forEach(b=>b.hidden=!b.textContent.toLowerCase().includes($('filterDesign').value.trim().toLowerCase()))
 for(let i=0;i<17;i++)click('familyChoice'+i,()=>{
 $('modal').close();if(mode==='manual')$('general').click()
 $('family').value=i;hint();$('templates').scrollIntoView({block:'start'});$('freq').focus({preventScroll:true})
 })
})
$('list').insertAdjacentHTML('beforebegin','<input type="search" id="filterParts" placeholder="Find part by name or type">')
function filterModel(){
 const q=$('filterParts').value.toLowerCase().trim()
 for(const b of $('list').querySelectorAll('button.item')){
  const o=project.objects[Number(b.id.slice(4))]
  b.hidden=!!q&&!!o&&!(o.name+' '+o.type).toLowerCase().includes(q)
 }
 for(const group of $('list').querySelectorAll('details')){
  group.hidden=!!q&&!group.querySelector('button:not([hidden])')
  if(q&&!group.hidden)group.open=true
 }
}
$('filterParts').oninput=filterModel
new MutationObserver(filterModel).observe($('list'),{childList:true})
click('openParts',()=>{$('filterParts').scrollIntoView({block:'start'});$('filterParts').focus({preventScroll:true})})
click('openDetails',()=>{$('props').parentNode.scrollIntoView({block:'start'})})
for(let [id,ref] of [['checkMesh','verify'],['checkPorts','matrix'],['checkCases','audit']])click(id,()=>$(ref).click())
click('checkResults',reports)
function advancedView(enabled){
 $('advanced').hidden=!enabled
 if(enabled){browserPanel.closest('aside').scrollTop=0}
}


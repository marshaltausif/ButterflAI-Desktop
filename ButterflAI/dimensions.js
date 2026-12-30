function expressionEditor(){
 if(project.construction){window.editConstruction('variables');return}
 const o=project.objects[selected]
 if(!o)throw Error('Select the part to dimension first.')
 const dims=Object.fromEntries(Object.entries(o).filter(([k])=>['a','b','r','pts','z','h','er','loss','sigma'].includes(k)))
 let initial={...dims,...(o.formulas||{})}
 modal('Design variables · '+o.name,'<p>Define shared dimensions in mm, one per line. Replace coordinate values below with quoted expressions, for example ["-span/2",0,"height"]. Use pi, parentheses, +, -, * and /. References are resolved for every linked part together.</p><label>Project variables<textarea rows="4" id="vars" placeholder="span = 44&#10;height = span / 20"></textarea></label><label>Selected part · JSON<textarea id="formulas" rows="9" style="font:14px monospace"></textarea></label><small>Numeric fields become fixed values. Edit formula-linked dimensions here. Moving or scaling linked parts requires detaching their formulas first.</small><p id="resolved"></p><div class="row"><button id="checkVar">Preview</button><button id="unlink">Detach this part</button><button class="primary" id="link">Apply to model</button></div>')
 $('vars').value=project.variables||''
 $('formulas').value=JSON.stringify(initial,null,1)
 click('unlink',()=>{let d=clone(project);delete d.objects[selected].formulas;set(d,selected,false);$('modal').close()})
 for(const id of ['link','checkVar'])click(id,async()=>{
 let area=$('resolved')
 try{
 const data=JSON.parse($('formulas').value)
 const reply=await api('dimensions',{project,variables:$('vars').value,selected,formulas:data})
 validate(reply.project)
 if(id==='link'){set(reply.project,selected,false);$('modal').close()}
 else area.textContent=Object.entries(reply.values).map(([k,v])=>k+' = '+Number(v.toPrecision(6))).join(' · ')+' → '+JSON.stringify(reply.project.objects[selected],(k,v)=>k==='formulas'?undefined:v)
 }catch(e){area.textContent=e.message}
 })
}
$('explore').insertAdjacentHTML('beforeend','<button class="wide" id="expressions">ƒx　Design variables</button>')
click('expressions',expressionEditor)

{
const select=$('provider'), settings=new Map()
for(const [key,label] of Object.entries({groq:'Groq API',router:'OpenRouter',lmstudio:'LM Studio'}))select.add(new Option(label,key))
select.options[0].textContent='Ollama · Local'
select.options[1].textContent='ChatGPT via Codex'
select.options[2].textContent='OpenAI API'
const menu=document.createElement('button')
menu.textContent='Connections';menu.id='connections'
$('systemState').after(menu)
$('providerCheck').textContent='Settings'
$('providerCheck').onclick=()=>menu.click()
let reference=''
const setup=()=>settings.get(select.value)||{}
function state(){
 const p=select.value,c=setup()
 if(p!=='blueprint')$('providerNote').textContent=({local:'Ollama · '+(c.model||'qwen3:4b')+' · on this PC',chatgpt:'Signed-in Codex account · uses your plan',lmstudio:'Local server · port 1234',api:'OpenAI · separate API billing',router:'Online · OpenRouter',groq:'Online · Groq'}[p])+(c.model&&p!=='local'?' · '+c.model:'')+(reference?' · reference attached':'')
}
select.addEventListener('change',state);state()
menu.onclick=()=>{
 modal('AI connections',`<div id="connectionsBox"><label>Design engine<select id="engineChoice"></select></label><p id="providerHelp"></p><label id="modelLine">Model ID<input id="modelChoice" list="installedModels" maxlength="150" autocomplete="off"><datalist id="installedModels"></datalist></label><label id="secretLine">API key · held in this page until reload<input id="credential" type="password" autocomplete="off" maxlength="512"></label><p id="connStatus" role="status"></p><label><input type="checkbox" id="fixOnce"> Allow one extra model request to repair invalid geometry</label><div class="row"><button id="diagnose">Check setup</button><button id="useConnection" class="primary">Use connection</button></div></div>`)
 const e=$('engineChoice')
 for(const x of select.options)if(x.value!=='blueprint')e.add(new Option(x.text,x.value))
 e.value=select.value==='blueprint'?'local':select.value
 e.onchange=()=>{
  const p=e.value,c=settings.get(p)||{}
  $('providerHelp').textContent=({local:'Check setup starts local Ollama and lists installed models. No download.',chatgpt:'Uses your Codex CLI login. No API key needed.',api:'Uses OpenAI Responses. Leave the key blank to use the server environment.',router:'Sends your brief to OpenRouter and its selected model. Enter provider/model.',groq:'Uses Groq chat completions. Choose a JSON-capable model.',lmstudio:'Start the LM Studio server at 127.0.0.1:1234 and enter the loaded model ID.'})[p]
  $('modelChoice').value=c.model||(p==='local'?'qwen3:4b':'')
  $('modelLine').hidden=p==='chatgpt';$('secretLine').hidden=!['groq','router','api'].includes(p)
  $('credential').value=c.apiKey||'';$('fixOnce').checked=c.repair??(p==='local')
  $('installedModels').replaceChildren();$('connStatus').textContent=''
 }
 e.onchange()
 $('diagnose').onclick=async()=>{
  const p=e.value,txt=$('connStatus');txt.textContent='Checking…'
  try{
   if(p==='local'){
    const {models}=await api('localModels')
    if(e.value!==p)return
    $('installedModels').replaceChildren(...models.map(m=>new Option(m,m)))
    if(!models.includes($('modelChoice').value))$('modelChoice').value=models[0]||''
    txt.textContent=models.length?'Available · '+models.join(', '):'No models installed. Pull a model with Ollama first.'
   }else if(p==='chatgpt')txt.textContent=(await api('providers')).chatgpt?'Codex signed in. Inference runs when you choose Design.':'Sign in using codex login.'
   else txt.textContent=(!($('modelChoice').value.trim())&&p!=='api')?'Enter a model ID.':p!=='lmstudio'&&!$('credential').value&&!(p==='api'&&(await api('providers')).api)?'API key missing.':'Configuration present. Choose Design to test inference.'
  }catch(err){txt.textContent=err.message}
 }
 $('useConnection').onclick=()=>{
  settings.set(e.value,{model:$('modelChoice').value.trim(),apiKey:$('credential').value.trim(),repair:$('fixOnce').checked})
  select.value=e.value;select.dispatchEvent(new Event('change'));$('modal').close()
 }
 $('modal').addEventListener('close',()=>{if($('credential'))$('credential').value=''},{once:true})
}
const tools=document.createElement('div');tools.id='briefTools'
tools.innerHTML='<button id="addPaper">+ Reference</button><button id="sampleBrief">Try a brief</button>'
$('guided').append(tools)
let k=0
$('sampleBrief').onclick=()=>{
 if(briefInput.value.trim()&&!confirm('Replace the current brief?'))return
 if(select.value==='blueprint'){select.value='local';select.dispatchEvent(new Event('change'))}
 briefInput.value=['915 MHz dipole along Z with a 4 mm gap','Square wire loop in XY at 1.25 GHz','Design a 5.8 GHz monopole over a square ground plane','2.45 GHz bowtie antenna with a 2 mm gap'][k++%4];briefInput.dispatchEvent(new Event('input'));briefInput.focus()
}
$('addPaper').onclick=()=>{
 modal('Design reference','<p>Search sends only keywords to Europe PMC. Attach selected dimensions or paste your own notes. Attached text goes to your chosen model with the next brief.</p><div class="row"><input id="termsV1" placeholder="Vivaldi antenna"><button id="searchV1">Search papers</button></div><div id="refsV1"></div><textarea id="refNote" rows="5" maxlength="1600" placeholder="Reference dimensions in mm"></textarea><button class="primary" id="attachV1">Save reference</button>')
 $('refNote').value=reference
 $('searchV1').onclick=async()=>{
  const host=$('refsV1');host.textContent='Searching…'
  try{
   const rows=await api('literature',{query:$('termsV1').value})
   host.textContent=rows.length?'Select a paper to read its dimensions.':'No open-access matches. Try fewer keywords.'
   for(const row of rows){
    let b=document.createElement('button');b.textContent=row.title;host.append(b)
    b.onclick=async()=>{try{const r=await api('literature',{id:row.id});host.textContent='Choose a passage, then edit the reference below.'
    for(const t of r){const b=document.createElement('button');b.textContent=t;host.append(b);b.onclick=()=>$('refNote').value=(row.id+' '+t).slice(0,1600)}}catch(err){host.textContent=err.message}}
   }
  }catch(err){host.textContent=err.message}
 }
 $('attachV1').onclick=()=>{reference=$('refNote').value.trim();$('addPaper').textContent=reference?'Edit reference':'+ Reference';state();$('modal').close()}
}
window.prepareDraft=()=>{
 const cfg={repair:select.value==='local',...setup(),reference}
 if(!cfg.model)delete cfg.model
 return cfg
}
}

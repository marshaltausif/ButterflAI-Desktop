from pathlib import Path
from html import escape
import base64
def read(f):return Path(f).read_text(encoding='utf-8-sig')
def write(f,s):Path(f).write_text(s,encoding='utf8')
nav=body=''
for i,part in enumerate((read('Guide.txt')+'\n'+read('Guide2.txt')).split('## ')[1:],1):
 title,*rows=part.strip().splitlines()
 nav+=f'<a href="#s{i}">{i:02}　{title}</a>'
 body+=f'<section id="s{i}"><h2>{title}</h2>'
 for row in rows:
  if row.strip():
   k,v=map(escape,row.split('|',1))
   body+=f'<article><strong>{k}</strong><div>{v}</div></article>'
 body+='</section>'
logo=base64.b64encode(Path('brand.jpeg').read_bytes()).decode()
write('ButterflAI-Guide.html','''<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ButterflAI • Studio handbook</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#091121;color:#c4d3ea;font:15px/1.55 "Segoe UI",sans-serif}header{position:sticky;top:0;background:#101e36;display:flex;align-items:center;gap:14px;padding:14px 3%;border-bottom:1px solid #283955}b,h1,h2{color:#f7fbff}b{font-size:21px}span,strong{color:#9ecaff}input,button{font:inherit;border:1px solid #405575;border-radius:8px;color:white;background:#091426;padding:8px 12px;min-width:0}input{flex:1}button{cursor:pointer}main{display:grid;grid-template-columns:245px 1fr;gap:4%;padding:20px 3%;max-width:1370px;margin:auto}nav{position:sticky;top:92px;max-height:calc(100vh - 110px);overflow:auto;align-self:start}a{display:block;color:#b3c7e6;text-decoration:none;padding:7px 4px;font-size:14px}a:hover,button:hover{background:#234570}section{scroll-margin-top:90px;margin-bottom:42px}article{border-top:1px solid #273650;display:grid;grid-template-columns:29% 1fr;gap:4%;padding:14px 0}h1{letter-spacing:-1px;font-size:32px;margin:0}h2{font-size:22px}aside{float:right;background:url(data:image/jpeg;base64,'''+logo+''') center 35%/230% auto;width:90px;height:75px;mix-blend-mode:screen}[hidden]{display:none}
@media(max-width:860px){main,article{display:block}nav{position:static;max-height:145px;margin-bottom:24px}strong{display:block;margin-bottom:5px}b{display:none}}
@media print{header,nav,aside{display:none}main,article{display:block}body,h1,h2,strong,span{background:white;color:black}body{font-size:10pt}article{break-inside:avoid}h2{break-after:avoid}}
</style><header><b>Butterfl<span>AI</span></b><input type=search placeholder="Find a control, antenna or warning…" aria-label="Search guide"><button onclick="print()">Print / PDF</button></header><main><nav>'''+nav+'''</nav><div><aside></aside><span>EM STUDIO　 /　 WINDOWS</span><h1>Studio handbook</h1><p id=count></p>'''+body+'''</div></main><script>
const q=document.querySelector('input'),links=document.querySelectorAll('a')
function filter(){let n=0;document.querySelectorAll('section').forEach((s,i)=>{let hits=0;for(let a of s.querySelectorAll('article')){let t=(s.firstChild.textContent+' '+a.firstChild.textContent+' '+a.lastChild.textContent).toLowerCase();a.hidden=!q.value.toLowerCase().trim().split(/\\s+/).every(x=>t.includes(x));if(!a.hidden)hits++}n+=hits;links[i].hidden=s.hidden=!hits});document.getElementById('count').textContent=n?n+(n==1?' entry':' entries')+'  ·  Print saves the visible topics. Clear search for the complete report.':'No entries found. Try a shorter word.';scrollTo(0,0)}
q.oninput=filter;filter()</script></html>''')
app=read('app.js')
old=next(x for x in app.splitlines() if x.startswith("click('help'"))
write('app.js',app.replace(old,"""$('help').title='Studio handbook and limitations';
click('help',()=>{modal('ButterflAI · Guide','<iframe id="handbook" title="Studio handbook"></iframe>');$('handbook').srcdoc=new TextDecoder().decode(Uint8Array.from(atob('GUIDEBOOK64'),c=>c.charCodeAt(0)))})
const studioLogo=document.querySelector('header .logo')
studioLogo.title='Replay opening';studioLogo.style.cursor='pointer';studioLogo.onclick=()=>window.replaySky()
""") if 'GUIDEBOOK64' not in app else app)
b=read('bundle.py')
if 'GUIDEBOOK64' not in b:write('bundle.py',b.replace(".replace('BRANDSOURCE'",".replace('<header>',read('welcome.html')+'<header>',1).replace('BRANDSOURCE'").replace("b64(p.encode())))","b64(p.encode())).replace('GUIDEBOOK64',b64(Path('ButterflAI-Guide.html').read_bytes())))").replace("+' */</style>')","+' */</style>',1)"))


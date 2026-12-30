from prepare_ai import sync
sync()
from pathlib import Path
from base64 import b64encode
import subprocess,os
os.chdir(Path(__file__).resolve().parent)
Path('main.js').write_text(Path('app.js').read_text(encoding='utf8').replace('/* BUTTER */', '\n'.join(Path(n).read_text(encoding='utf8') for n in ['autoSize.js','workspace.js','experiments.js','deck.js','plots.js','precisionTools.js','evidencePanel.js','reportChecks.js','navigator.js','verifyUI.js','studyUI.js','dimensions.js','constructionUI.js','workbench18.js']))+'\n'+Path('studio4.js').read_text(encoding='utf-8-sig')+'\n;'+Path('connections.js').read_text(encoding='utf-8-sig'),encoding='utf8')
subprocess.run([os.getenv('ESBUILD',str(Path('node_modules/@esbuild/win32-x64/esbuild.exe').resolve())),'main.js','--bundle','--minify','--outfile=app.min.js'],check=True)
read=lambda f:Path(f).read_text(encoding='utf8')
b64=lambda b:b64encode(b).decode()
s=read('shell.html').replace('</style>',read('butter.css')+read('studio4.css').lstrip('\ufeff')+read('launch_v1.css').lstrip('\ufeff')+read('construction.css').lstrip('\ufeff')+'</style>').replace('<header>',read('welcome.html').replace('ARRIVAL64',b64(Path('arrival.mp4').read_bytes())).replace('DEPARTURE64',b64(Path('departure.mp4').read_bytes()))+'<header>',1).replace('MARK20',b64(Path('butterfly-mark.png').read_bytes())).replace('BRANDSOURCE',b64(Path('brand.jpeg').read_bytes())).replace('REGULAR',b64(Path('400Regular.woff').read_bytes())).replace('BOLD',b64(Path('700Bold.woff').read_bytes()))
for tag,f in [('RF','rf.js'),('MODELS','models.js'),('BUNDLE','app.min.js')]:
    s=s.replace('/*'+tag+'*/',read(f).replace('</script','<\\/script').replace('DEMODATA',b64(Path('examples/Two-port/result.json').read_bytes())).replace('GUIDEBOOK64',b64(Path('ButterflAI-Guide.html').read_bytes())))
s=s.replace("CROSSEDNETWORK64",b64(b'['+Path('qa4/fixed1.json').read_bytes()+b','+Path('qa4/fixed2.json').read_bytes()+b']'))
s=s.replace('</style>','/* '+read('OFL.txt')+read('THREE-LICENSE.txt')+' */</style>',1)
Path('ButterflAI.html').write_text(s,encoding='utf8')

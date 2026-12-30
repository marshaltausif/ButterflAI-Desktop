from prepare_ai import sync
sync()
from pathlib import Path
import zipfile,ast,re,json,sys,shutil,hashlib
required=['generated_cad','requirements_ai','rf_features','design_service','ai_design','ai_transport','research','paper_sources','live_agent','construction','construction_occ','butter_window','cad_panel','cad_tools','cad_frame','cad_integrity','cad_path','cad_quick']
if __name__=='__main__':
 missing=[f for f in required if not Path(f+'.py').exists()]
 if missing:raise ValueError('Incomplete desktop build, missing '+', '.join(missing))
q=required+['construction_occ','start_windows','desktop11','embedded','solid','modes','resonator','driven','wave','line']
seen=set();deps=set()
while q:
 n=q.pop()
 if n in seen:continue
 p=Path(n+'.py')
 if not p.is_file():deps.add(n);continue
 seen.add(n)
 for t in ast.walk(ast.parse(p.read_text('utf-8-sig'))):
  if isinstance(t,ast.Import):q.extend(a.name.split('.')[0] for a in t.names)
  if isinstance(t,ast.ImportFrom) and t.module:q.append(t.module.split('.')[0])
print(sorted(seen),sorted(deps-set(sys.stdlib_module_names)))
files=[n+'.py' for n in seen]+['ButterflAI.html','ButterflAI.ico','WebView2Loader.dll','Wire-check.json','Splitwing-original.json','Splitwing-refined.json','THREE-LICENSE.txt','OFL.txt']
with zipfile.ZipFile('client10.zip','w',zipfile.ZIP_DEFLATED) as z:
 for n in sorted(files):
  b=Path(n).read_bytes()
  if re.search(rb'(?i)c:[\\/]+users[\\/]+[^\\/]+|sk-[a-zA-Z0-9]{32}',b):raise ValueError('Check credentials or local paths in '+n)
  z.writestr('ButterflAI/'+n,b)
 z.writestr('ButterflAI/Runtime.txt','ButterflAI Studio uses FreeCAD for integrated CAD. FreeCAD, openEMS, Python, NumPy, SciPy, h5py and Microsoft WebView2 retain their respective copyrights and licenses. See installed package license files. https://www.freecad.org/ https://www.openems.de/ https://developer.microsoft.com/microsoft-edge/webview2/')
 from study_archive import add_studies
 add_studies(z)
 if Path('WebView2-license.txt').exists():z.write('WebView2-license.txt','ButterflAI/WebView2-license.txt')
print(Path('client10.zip').stat().st_size)
if Path('setup10.cs').exists():Path('setup10.g.cs').write_text(Path('setup10.cs').read_text('utf-8-sig').replace('/*PINS*/',','.join('new string[]'+json.dumps(a).replace('[','{').replace(']','}') for a in json.loads(Path('pins10.json').read_text()))),encoding='utf-8-sig')

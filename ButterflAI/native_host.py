import json,os,tempfile,subprocess,sys,time,threading,uuid,urllib.request
from pathlib import Path
home=Path(__file__).resolve().parent
exe=home.parent/'FreeCAD'/'FreeCAD_26.3-Windows-x86_64'/'bin'/'freecad.exe'
if not exe.exists():
 for root in (Path(os.getenv('ProgramFiles','C:/Program Files')),Path(os.getenv('LOCALAPPDATA',str(home)))/'Programs'):
  candidates=sorted(root.glob('FreeCAD*/bin/freecad.exe'))
  if candidates:
   exe=candidates[-1];break
lock=threading.Lock()
folder=None
def request(mode,project=None):
 if folder is None:raise ValueError('Open ButterflAI from its desktop shortcut to use integrated CAD.')
 with lock:
  key=uuid.uuid4().hex
  f=folder/'request.json'
  if f.exists():raise ValueError('Previous CAD command still pending')
  tmp=folder/'send.tmp'
  tmp.write_text(json.dumps(dict(id=key,mode=mode,project=project),allow_nan=False),encoding='utf8');tmp.replace(f)
  out=folder/(key+'.json')
  for _ in range(1200):
   if out.exists():
    d=json.loads(out.read_text());out.unlink()
    if 'error' in d:raise ValueError(d['error'])
    return d
   time.sleep(.1)
  raise ValueError('CAD has not replied. Check for an open modal dialog.')
def run(executable=exe,testing=False):
 global folder
 import studio
 server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Service)
 server.host='127.0.0.1:'+str(server.server_port)
 url='http://'+server.host+'/'
 folder=Path(tempfile.mkdtemp(prefix='butter-',dir=home))
 (home/('test-url.txt' if testing else 'last-url.txt')).write_text(url)
 env=dict(os.environ,BUTTER_SESSION=str(folder),BUTTER_URL=url,OLLAMA_HOST='127.0.0.1:11434',OLLAMA_NO_CLOUD='1')
 env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 print(folder,url,flush=True) if sys.stdout else None
 if not executable.is_file():
  import webbrowser
  webbrowser.open(url)
  import ctypes
  ctypes.windll.user32.MessageBoxW(0,'ButterflAI is running in your browser. Install FreeCAD for integrated solid editing. Save your work before stopping the server. Click OK to stop ButterflAI.','ButterflAI Studio',64)
  server.shutdown()
  return
 runtime=executable.with_name('pythonw.exe')
 if not runtime.is_file():raise RuntimeError('ButterflAI requires a CAD distribution with a bundled Python runtime.')
 env['PYTHONNOUSERSITE']='1'
 env['QT_PLUGIN_PATH']=str(runtime.parent.parent/'lib/qt6/plugins')
 env['QT_QPA_PLATFORM_PLUGIN_PATH']=str(runtime.parent.parent/'lib/qt6/plugins/platforms')
 cmd=[str(runtime),'-X','utf8',str(home/'desktop11.py')]
 if testing:cmd.append('--test-window')
 proc=subprocess.Popen(cmd,cwd=executable.parent,env=env)
 proc.wait();server.shutdown()
 if not (folder/'shell.log').exists():raise RuntimeError('CAD did not initialize. See '+str(folder))
if __name__=='__main__':
 sys.modules['native_host']=sys.modules[__name__]
 run(Path(sys.argv[1]),True)



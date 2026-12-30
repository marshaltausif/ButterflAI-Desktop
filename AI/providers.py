"""Local model availability. Never start or download a model during Studio launch."""
import json,os,subprocess,time,threading,urllib.request
from pathlib import Path
lock=threading.Lock()
def local_ready():
 http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
 try:
  with http.open('http://127.0.0.1:11434/api/tags',timeout=1.5) as f:
   return [m['name'] for m in json.load(f)['models']]
 except Exception:return None
def ensure_local():
 with lock:
  if local_ready() is not None:return
  exe=Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/ollama.exe'
  if not exe.is_file():raise ValueError('Install Ollama to use Local Qwen.')
  proc=subprocess.Popen([str(exe),'serve'],env=dict(os.environ,OLLAMA_NO_CLOUD='1',OLLAMA_HOST='127.0.0.1:11434'),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL)
  for i in range(30):
   time.sleep(.4)
   if local_ready() is not None:return
   if proc.poll() is not None:break
  raise ValueError('Ollama did not start on this PC. No model request sent.')
def status(include_local=True):
 import chat_designer
 try:
  chat_designer.signed_client()
  signed=True;message='Codex signed in · no API key needed'
 except (ValueError,OSError) as exc:
  signed=False;message=str(exc)
 return dict(chatgpt=signed,codexMessage=message,api=bool(os.getenv("OPENAI_API_KEY","").strip()),local=local_ready() if include_local else None)

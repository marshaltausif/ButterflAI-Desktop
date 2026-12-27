"""Single-instance native desktop entrypoint."""
import os,sys,ctypes,hashlib,traceback,time,urllib.request,json
from pathlib import Path
home=Path(__file__).resolve().parent
os.chdir(home)
os.environ.update(OLLAMA_NO_CLOUD='1',OLLAMA_HOST='127.0.0.1:11434')
def main():
 k=ctypes.WinDLL('kernel32',use_last_error=True)
 k.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
 k.CreateMutexW.restype=ctypes.c_void_p
 handle=k.CreateMutexW(None,False,'Local\\ButterflAI-'+hashlib.sha256(str(home).lower().encode()).hexdigest()[:20])
 if not handle:raise ctypes.WinError(ctypes.get_last_error())
 if ctypes.get_last_error()==183:
  # A startup double click must not create a second process or another CAD window.
  for _ in range(80):
   try:
    (home/'focus.request').touch()
    return
   except OSError:time.sleep(.1)
  return
 for name in ('stdout','stderr','stdin'):
  if getattr(sys,name) is None:setattr(sys,name,open(os.devnull,'r' if name=='stdin' else 'w'))
 import native_host
 native_host.run()
if __name__=='__main__':
 try:main()
 except Exception:
  (home/'startup-error.log').write_text(traceback.format_exc())
  ctypes.windll.user32.MessageBoxW(0,'See startup-error.log in ButterflAI Studio.','ButterflAI startup',16)


"""Windows x64 WebView2 child of FreeCAD's Qt main window. COM slots from WebView2 SDK 1.0.3405.78."""
from ctypes import *
from ctypes.wintypes import RECT
import os,sys,traceback,uuid,json
from pathlib import Path
if __import__('sys').modules.get('FreeCAD'):
 from PySide import QtCore as Q,QtWidgets as W
 import FreeCAD as App,FreeCADGui as Gui
else:
 from PySide6 import QtCore as Q,QtWidgets as W
base=Path(__file__).resolve().parent
root=Path(os.environ['BUTTER_SESSION'])
url=os.environ['BUTTER_URL']
P=c_void_p;H=c_long;U=c_ulong;F=WINFUNCTYPE
def record(msg):
 with (root/'shell.log').open('a',encoding='utf8') as f:f.write(str(msg)+'\n')
def com(p,i,signature=(),*args):
 address=cast(p,POINTER(POINTER(P))).contents[i]
 ret=F(H,P,*signature)(address)(p,*args)
 if ret<0:raise OSError('WebView2 '+str(i)+' HRESULT '+hex(ret&0xffffffff))
 return ret
class Handler:
 def __init__(self,iid,fn):
  self.refs=1
  @F(U,P)
  def add(p):self.refs+=1;return self.refs
  @F(U,P)
  def release(p):self.refs-=1;return self.refs
  @F(H,P,P,POINTER(P))
  def query(p,q,out):
   if string_at(q,16) in (uuid.UUID(iid).bytes_le,uuid.UUID('00000000-0000-0000-c000-000000000046').bytes_le):
    out[0]=p;add(p);return 0
   out[0]=None;return -2147467262
  @F(H,P,H,P)
  def invoke(p,hr,v):
   try:
    if hr<0:raise RuntimeError(hex(hr&0xffffffff))
    fn(v)
   except Exception:record(traceback.format_exc())
   return 0
  self.callbacks=(query,add,release,invoke)
  self.table=(P*4)(*[cast(x,P) for x in self.callbacks])
  self.ptr=pointer(cast(self.table,P))
class Shell(W.QWidget):
 def __init__(self,main):
  super().__init__(main)
  self.main=main;self.panel=None;self.em=True;self.titleGuard=False
  self.setWindowFlags(Q.Qt.Widget)
  self.setObjectName('ButterflAIStudio')
  self.ctrl=None;self.web=P();self.busy=False
  self.setStyleSheet('background:#081322;color:#c0e8ff;font-size:20px')
  self.setLayout(W.QVBoxLayout());self.layout().addWidget(W.QLabel('ButterflAI   ·   Opening EM Studio…'),0,Q.Qt.AlignCenter)
  self.setGeometry(main.rect());self.show();self.raise_()
  # Calling winId on a Qt child promotes its siblings to native windows,
  # corrupting the geometry of FreeCAD's nested OpenGL views on Windows.
  # Use a dedicated Win32 child directly under the existing main window.
  self.parentHwnd=int(main.winId())
  new=windll.user32.CreateWindowExW
  new.restype=P
  new.argtypes=[U,c_wchar_p,c_wchar_p,U,c_int,c_int,c_int,c_int,P,P,P,P]
  self.hwnd=new(0,'STATIC','',0x46000000,0,0,1,1,self.parentHwnd,None,None,None)
  if not self.hwnd:raise WinError()
  main.installEventFilter(self)
  self.handlers=[Handler('4e8a3389-c9d8-4bd2-b6b5-124fee6cc14d',self.environment),Handler('6c4819f3-c9b7-4260-8127-c9f5bde7f68c',self.controller),Handler('49511172-cc67-4bca-9923-137112f4c4cc',lambda v:record(wstring_at(v) if v else 'null'))]
  self.loader=WinDLL(str(base/'WebView2Loader.dll'))
  create=self.loader.CreateCoreWebView2EnvironmentWithOptions
  create.argtypes=[c_wchar_p,c_wchar_p,P,P];create.restype=H
  self.timer=Q.QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(350)
  record('child '+str(self.hwnd)+' main '+str(int(main.winId())))
  hr=create(None,str(base/'web-profile'),None,self.handlers[0].ptr)
  if hr<0:raise RuntimeError(hex(hr&0xffffffff))
 def environment(self,p):
  record('environment ready')
  com(p,3,(P,P),self.hwnd,self.handlers[1].ptr)
 def controller(self,p):
  com(p,1);self.ctrl=p;com(p,25,(POINTER(P),),byref(self.web))
  self.fit();com(p,4,(c_int,),1);com(self.web,5,(c_wchar_p,),url)
  record('controller ready')
  W.QApplication.instance().aboutToQuit.connect(self.shutdown)
  Q.QTimer.singleShot(5500,self.inspect)
 def shutdown(self):
  if self.ctrl:
   com(self.ctrl,24);com(self.web,2);com(self.ctrl,2);self.ctrl=None
 def inspect(self):
  if self.ctrl:com(self.web,29,(c_wchar_p,P),"[document.title,document.querySelector('#toolsLine')?.innerText,document.querySelectorAll('canvas').length,innerWidth,innerHeight]",self.handlers[2].ptr)
 def js(self,text):
  if self.ctrl:com(self.web,29,(c_wchar_p,P),text,self.handlers[2].ptr)
 def check_window(self):
  hwnd=int(self.main.winId())
  child=bool(windll.user32.IsChild(P(hwnd),P(self.hwnd)))
  record(json.dumps(dict(view='Studio' if self.em else 'CAD',main=hwnd,web=self.hwnd,isChild=child,visible=self.isVisible(),dock=self.panel.isVisible() if self.panel else False,topLevel=self.isWindow(),dockDetached=self.panel.isFloating() if self.panel else False)))
  if not child or self.isWindow():raise RuntimeError('WebView lost CAD parent')
 def fit(self):
  if self.ctrl:
   r=RECT();windll.user32.GetClientRect(P(self.parentHwnd),byref(r))
   windll.user32.SetWindowPos(P(self.hwnd),None,0,0,max(1,r.right),max(1,r.bottom),0x10 | (0x40 if self.em else 0x80))
   com(self.ctrl,6,(RECT,),r)
 def eventFilter(self,obj,e):
  if obj==self.main and e.type()==Q.QEvent.Resize:
   self.setGeometry(obj.rect());self.fit()
  if obj==self.main and e.type()==Q.QEvent.Move and self.ctrl:
   try:com(self.ctrl,23)
   except OSError as exc:record(exc)
  return False
 def switch(self,em):
  self.em=em
  if hasattr(self.main,'pages'):self.main.pages.setCurrentIndex(0 if em else 1)
  if not em:windll.user32.ShowWindow(P(self.hwnd),0)
  if em:
   if self.panel:self.panel.hide()
   self.setGeometry(self.main.rect());self.show();self.raise_();self.fit()
  else:
   if not App.ActiveDocument:App.newDocument('ButterflAI')
   if not getattr(self,'firstCAD',False):
    Gui.activateWorkbench('PartWorkbench');self.firstCAD=True
   if not hasattr(self.panel,'designInputs'):
    import generated_cad
    self.panel.designInputs=generated_cad.Inputs(self.panel)
   self.hide();self.panel.show();self.panel.raise_()
   self.main.resizeDocks([self.panel],[245],Q.Qt.Horizontal)
   Q.QTimer.singleShot(300,lambda:Gui.activeDocument().activeView().fitAll() if Gui.activeDocument() and not self.em else None)
   if Gui.activeDocument():Gui.activeDocument().activeView().fitAll()
  Q.QTimer.singleShot(750,self.check_window)
  if self.ctrl:
   com(self.ctrl,4,(c_int,),int(em))
   if em:com(self.ctrl,12,(c_int,),0)
  record('EM Studio' if em else 'Native CAD')
 def poll(self):
  if self.busy:return
  self.busy=True
  try:
   if self.em and self.isVisible():self.raise_()
   activate=base/'focus.request'
   if activate.exists():
    activate.unlink(missing_ok=True)
    if self.main.isMinimized():self.main.showMaximized()
    self.main.raise_();self.main.activateWindow();record('Reused window')
   f=root/'request.json'
   if not f.exists():return
   cmd=json.loads(f.read_text(encoding='utf8'));f.unlink()
   try:
    mode=cmd['mode'];response={}
    if mode in ('build','assemble','cad','generated') and hasattr(self,'loadCAD'):self.loadCAD()
    if mode=='activate':self.main.showMaximized();self.main.raise_();self.main.activateWindow()
    elif mode=='cad':
     name=(cmd.get('project') or {}).get('document')
     if name and name in App.listDocuments():App.setActiveDocument(name)
     if name and name not in App.listDocuments():response['missing']=True
     else:self.switch(False)
    elif mode=='inspect':self.check_window();self.inspect();response={'em':self.em,'main':int(self.main.winId()),'dock':bool(self.panel and self.panel.isVisible())}
    elif mode=='studio':self.switch(True);self.inspect()
    elif mode=='generated':
     import generated_cad
     if not getattr(self,'firstCAD',False):
      Gui.activateWorkbench('PartWorkbench');self.firstCAD=True
     response=generated_cad.create(cmd['project'])
     self.switch(False)
     self.panel.designInputs.sync()
     self.panel.message('Edit design dimensions here. Save a new FCStd to keep your changes.')
    elif mode in ('build','assemble'):
     from cad_commands import construct
     response=construct(cmd['project'])
     if mode=='build':self.switch(False)
    else:raise ValueError('Unknown command')
   except Exception as e:record(traceback.format_exc());response={'error':str(e)}
   out=root/'reply.tmp';out.write_text(json.dumps(response));out.replace(root/(cmd['id']+'.json'))
  finally:self.busy=False
def launch():
 import freecad_link
 main=Gui.getMainWindow()
 from PySide import QtGui
 windll.shell32.SetCurrentProcessExplicitAppUserModelID(c_wchar_p('ButterflAI.Studio.1'))
 icon=QtGui.QIcon(str(base/'ButterflAI.ico'))
 if not icon.isNull():
  W.QApplication.instance().setWindowIcon(icon)
  main.setWindowIcon(icon)
  main.windowIconChanged.connect(lambda changed:main.setWindowIcon(icon) if changed.cacheKey()!=icon.cacheKey() else None)

 shell=Shell(main);main.butterShell=shell
 from cad_panel import Panel
 shell.panel=Panel(shell)
 shell.raise_()
 Q.QTimer.singleShot(1800,shell.check_window)
 def renamed(title):
  if not shell.titleGuard and 'ButterflAI Studio' not in title:
   shell.titleGuard=True
   label=title.split(' - FreeCAD')[0].strip()
   main.setWindowTitle('ButterflAI Studio  ·  '+('Antenna design' if not label or label.startswith('FreeCAD') else label))
   shell.titleGuard=False
 main.windowTitleChanged.connect(renamed)
 main.showMaximized()
 main.setWindowTitle('ButterflAI Studio  ·  Antenna design')
 record('installed')



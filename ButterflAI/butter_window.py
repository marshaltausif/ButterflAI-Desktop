"""ButterflAI owns the Qt window. The CAD viewport stays inside the studio stack."""
import sys,os,ctypes,traceback
from pathlib import Path
base=Path(__file__).resolve().parent
root=Path(os.environ['BUTTER_SESSION'])
def note(s):
 with (root/'startup.log').open('a',encoding='utf8') as f:print(s,file=f,flush=True)
try:
 ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('ButterflAI.Studio.1')
 ctypes.windll.ole32.OleInitialize(None)
 note("Loading Qt")
 from PySide6 import QtCore as Q,QtWidgets as W,QtGui as G
 Q.QCoreApplication.setAttribute(Q.Qt.AA_ShareOpenGLContexts)
 app=W.QApplication(['ButterflAI'])
 app.setApplicationName('ButterflAI Studio')
 ico=G.QIcon(str(base/'ButterflAI.ico'));app.setWindowIcon(ico)
 import embedded
 class Window(W.QMainWindow):
  cad=None
  def closeEvent(self,event):
   if self.cad and not self.cad.close():event.ignore();return
   super().closeEvent(event)
 window=Window()
 window.setWindowTitle('ButterflAI Studio');window.setWindowIcon(ico)
 window.resize(1280,840)
 class Gate(Q.QObject):
  def eventFilter(self,obj,event):
   if event.type()==Q.QEvent.Show and obj is not window and isinstance(obj,(W.QMainWindow,W.QSplashScreen)) and obj.isWindow():
    obj.setAttribute(Q.Qt.WA_DontShowOnScreen,True)
   return False
 def load():
  if window.cad is not None:return
  note('CAD requested')
  gate=Gate();app.installEventFilter(gate)
  try:
   import FreeCAD,FreeCADGui
   embedded.App,embedded.Gui=FreeCAD,FreeCADGui
   FreeCADGui.showMainWindow()
   cad=FreeCADGui.getMainWindow()
   cad.hide();cad.setAttribute(Q.Qt.WA_DontCreateNativeAncestors,True);cad.setParent(window,Q.Qt.Widget)
   cad.setAttribute(Q.Qt.WA_DontShowOnScreen,False)
   window.pages.addWidget(cad)
   window.cad=cad

   app.setWindowIcon(ico);window.setWindowIcon(ico);window.setWindowTitle('ButterflAI Studio')
   note("Main ready")
   note('CAD loaded '+str((cad.isWindow(),cad.parent() is window)))
  except Exception:
   note(traceback.format_exc());raise
  finally:app.removeEventFilter(gate)
 window.setAttribute(Q.Qt.WA_NativeWindow,True)
 splash=W.QLabel('ButterflAI Studio   ·   Loading design tools…')
 splash.setStyleSheet('background:#081326;color:#c4dcff;font:24px Segoe UI;')
 splash.setAlignment(Q.Qt.AlignCenter)
 window.pages=W.QStackedWidget()
 window.setCentralWidget(window.pages)
 window.pages.addWidget(splash)
 assert window.pages.currentIndex()==0
 window.showMaximized();app.processEvents()
 load()
 app.processEvents()
 shell=embedded.Shell(window);shell.loadCAD=load
 from cad_panel import Panel
 shell.panel=Panel(shell);shell.raise_()
 note('ButterflAI '+str((window.windowTitle(),window.windowIcon().isNull(),'FreeCAD' in sys.modules)))
 if '--test-window' in sys.argv:
  def test():
   try:
    shell.inspect();shell.check_window();load();shell.switch(False)
    note('part '+str((embedded.App.ActiveDocument.Name,window.cad.isVisible(),window.pages.currentIndex())))
    Q.QTimer.singleShot(3500,back)
   except Exception:note(traceback.format_exc());app.quit()
  def back():
   shell.switch(True);shell.inspect();shell.check_window();note('back '+str([w.windowTitle() for w in app.topLevelWidgets() if w.isVisible()]))
   Q.QTimer.singleShot(1500,app.quit)
  Q.QTimer.singleShot(7000,test)
  Q.QTimer.singleShot(65000,app.quit)
 app.exec()
except BaseException:
 note(traceback.format_exc());raise




"""Docked controls live on the same QMainWindow as the CAD viewport and Studio."""
from PySide import QtCore as Q,QtWidgets as W
import FreeCAD as App,FreeCADGui as Gui
import freecad_link as link
import json
class Panel(W.QDockWidget):
 def __init__(self,host):
  super().__init__('ButterflAI',host.main)
  self.host=host
  self.setObjectName('ButterflAICadPanel')
  self.setFeatures(W.QDockWidget.NoDockWidgetFeatures)
  self.setAllowedAreas(Q.Qt.RightDockWidgetArea)
  self.setTitleBarWidget(W.QWidget())
  w=W.QWidget();w.setObjectName('emPanel')
  self.setWidget(w);w.setMinimumWidth(220)
  w.setStyleSheet('''#emPanel{background:#f6f8fc}#emPanel QLabel{color:#526780;font-size:12px;background:transparent}
   #emPanel QPushButton{background:#ffffff;color:#18305a;text-align:left;border-radius:5px;padding:9px;border:1px solid #cbd8e6}
   #emPanel QPushButton:hover{background:#e1eeff}#emPanel QPushButton#major{background:#165cdb;color:white;border-color:#718bf9;font-weight:bold}
   #emPanel QLabel#brand{font-size:21px;color:#14284b;font-weight:bold}#emPanel QLabel#section{font-size:11px;color:#145aaf;font-weight:bold}''')
  layout=W.QVBoxLayout(w);layout.setContentsMargins(13,13,13,16);layout.setSpacing(7)
  def label(text,kind=''):
   t=W.QLabel(text);t.setTextFormat(Q.Qt.PlainText);t.setWordWrap(True);t.setObjectName(kind);layout.addWidget(t);return t
  def button(name,fn,primary=False):
   b=W.QPushButton(name);layout.addWidget(b);b.clicked.connect(lambda checked=False:self.run(fn))
   if primary:b.setObjectName('major')
   return b
  label('ButterflAI','brand')
  label('CAD   /   ELECTROMAGNETICS','section')
  button('←   EM Studio',lambda:host.switch(True),True)
  button('Design assistant',lambda:self.goto('assistant'))
  button('Specialist analysis',lambda:self.goto('expert'))
  layout.addSpacing(9)
  self.count=label('BODY SELECTION','section')
  button('Assign material',link.material)
  button('Feed from two vertices',link.feed)
  button('Select visible bodies',self.select)
  button('Sync all visible →',self.visible)
  button('Send selection to Studio →',self.transfer,True)
  self.status=label('Sync for review in Studio. Use Ctrl+S to save your native model.')
  layout.addStretch(1)
  self.timer=Q.QTimer(self);self.timer.timeout.connect(self.sync);self.timer.start(600)
  host.main.addDockWidget(Q.Qt.RightDockWidgetArea,self)
  self.hide()
 def sync(self):
  if self.isVisible():self.count.setText('SELECTED   /   '+str(len(Gui.Selection.getSelection())))
 def run(self,fn):
  try:fn()
  except Exception as e:self.status.setText(str(e)[:220])
 def select(self):
  if not App.ActiveDocument:raise ValueError('Open a CAD document first.')
  Gui.Selection.clearSelection()
  for o in App.ActiveDocument.Objects:
   if o.Visibility and hasattr(o,'Shape') and not o.Shape.isNull() and (o.Shape.Faces or getattr(o,'ButterflAI_Port',False)):
    Gui.Selection.addSelection(o)
 def visible(self):
  self.select()
  if not Gui.Selection.getSelection():raise ValueError('No visible solids, sheets or feeds.')
  self.transfer()
 def goto(self,view):
  self.host.switch(True)
  self.host.js("window.butterNavigate("+json.dumps(view)+")")
 def transfer(self):
  key=link.publish(Gui.Selection.getSelection())
  self.host.switch(True);self.host.js("window.butterNavigate('snapshot',"+json.dumps(key)+","+json.dumps(App.ActiveDocument.Name)+")")


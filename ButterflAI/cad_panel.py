"""Docked modeling and EM controls in the ButterflAI desktop window."""
from PySide6 import QtCore as Q, QtWidgets as W
import FreeCAD as App, FreeCADGui as Gui
import freecad_link as link
import cad_integrity as integrity
from cad_tools import Palette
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
  self.setWidget(w);w.setMinimumWidth(258)
  w.setStyleSheet("""
  #emPanel,#emPanel QScrollArea,#emPanel QScrollArea QWidget{background:#f6f8fc;color:#193452;font:12px "Segoe UI"}
  #emPanel QLabel{color:#415775;font:12px "Segoe UI";background:transparent}
  #emPanel QPushButton,#emPanel QLineEdit,#emPanel QComboBox,#emPanel QScrollArea QPushButton#tool{background:#fff;color:#18305a;border-radius:6px;padding:6px;border:1px solid #d1dced;min-height:17px}
  #emPanel QScrollArea QPushButton#tool{padding:5px 3px;font-size:12px}
  #emPanel QPushButton:hover,#emPanel QScrollArea QPushButton#tool:hover{background:#e5efff;color:#154ba9;border-color:#8eb0ea}
  #emPanel QPushButton#major{background:#175cd3;color:white;border-color:#175cd3;font-weight:600}
  #emPanel QPushButton#major:hover{background:#104bae}
  #emPanel QLabel#brand{font:700 18px "Segoe UI";color:#102a50}
  #emPanel QLabel#section,#emPanel QScrollArea QLabel#section{font:600 11px "Segoe UI";color:#2155a1;padding:4px 0}
  #emPanel QLabel#info{background:#e9f1ff;padding:7px;border-radius:6px;color:#214b86}
  #emPanel QLabel#warning{background:#fff1df;padding:7px;border-radius:6px;color:#873c0d}
  #emPanel QScrollBar:vertical{width:10px;background:#edf2fc}
  #emPanel QScrollBar::handle:vertical{background:#b7c9e5;border-radius:4px;min-height:25px}
  """)
  layout=W.QVBoxLayout(w);layout.setContentsMargins(11,10,11,12);layout.setSpacing(6)
  def label(text,kind=''):
   a=W.QLabel(text);a.setTextFormat(Q.Qt.PlainText);a.setWordWrap(True);a.setObjectName(kind);layout.addWidget(a);return a
  def row(*buttons):
   h=W.QHBoxLayout();h.setSpacing(5);layout.addLayout(h)
   for text,fn,*major in buttons:
    b=W.QPushButton(text);b.setObjectName('major' if major else 'action')
    b.clicked.connect(lambda checked=False,cb=fn:self.run(cb));h.addWidget(b,1)
  label('COMMANDS','section')

  self.palette=Palette(self);layout.addWidget(self.palette,1)
  self.count=label('SELECTION','section')
  self.selection=label('Select a finished body to inspect it.')
  self.selection.setMaximumHeight(48)
  row(('Material / role',self.material),('Link feed',self.feed))
  row(('Select visible',self.select),('Update feeds',self.refresh_feeds))
  row(('Verify CAD',self.verify),('Send selected',self.transfer,True))
  row(('Verify and send visible',self.visible))
  self.status=label('Ctrl-select two vertices for a feed. Save the editable master as FCStd.','info')
  self.status.setMaximumHeight(84)
  from cad_frame import Frame
  self.frame=Frame(self)
  self.timer=Q.QTimer(self);self.timer.timeout.connect(self.sync);self.timer.start(500)
  host.main.addDockWidget(Q.Qt.RightDockWidgetArea,self)
  self.hide()
 def showEvent(self,event):
  super().showEvent(event);self.frame.display(True)
 def hideEvent(self,event):
  self.frame.display(False);super().hideEvent(event)
 def message(self,text,error=False):
  self.status.setToolTip(str(text));self.status.setText(str(text)[:128])
  self.status.setObjectName('warning' if error else 'info')
  self.status.style().unpolish(self.status);self.status.style().polish(self.status)
 def sync(self):
  if not self.isVisible():return
  try:
   self.frame.explorer.sync()
   items=Gui.Selection.getSelection();self.count.setText('SELECTION   /   '+str(len(items)))
   if not items:self.selection.setText('Select a solid, sheet or feed.');return
   o=items[0]
   text=o.Label[:24]
   if hasattr(o,'Shape') and not o.Shape.isNull():
    b=o.Shape.BoundBox;text+=' · '+integrity.role(o)+'\n'+' × '.join(f'{n:.4g}' for n in (b.XLength,b.YLength,b.ZLength))+' mm'
   self.selection.setText(text)
  except Exception:self.selection.setText('Recompute the selected feature.')
 def run(self,fn):
  try:
   self.message('Follow the active tool in the model or Tasks panel.')
   fn()
  except Exception as e:self.message(str(e),True)
 def select(self):
  objects=integrity.eligible(App.ActiveDocument)
  Gui.Selection.clearSelection()
  for o in objects:Gui.Selection.addSelection(o)
  if not objects:raise ValueError('No visible bodies or feeds. Reference parts are excluded.')
  self.message(str(len(objects))+' model objects selected.')
 def feed(self):
  refs=[(s.Object,sub) for s in Gui.Selection.getSelectionEx() for sub in s.SubElementNames if sub.startswith('Vertex')]
  p=integrity.link_port(refs);self.message(p.Label+' linked. Update feeds after moving the conductors.')
 def material(self):
  items=Gui.Selection.getSelection()
  if not items:raise ValueError('Select finished bodies or sheets.')
  o=items[0]
  dialog=W.QDialog(self);dialog.setWindowTitle('ButterflAI · Material assignment')
  form=W.QFormLayout(dialog);kind=W.QComboBox()
  kind.addItems(['PEC','Dielectric','Conductor','Reference'])
  kind.setCurrentText(integrity.role(o));form.addRow('Role',kind)
  def field(title,default,lo,hi):
   s=W.QDoubleSpinBox();s.setDecimals(8);s.setRange(lo,hi);s.setValue(default);form.addRow(title,s);return s
  er=field('Relative permittivity',getattr(o,'ButterflAI_Er',0) or 1,1,100)
  loss=field('Loss tangent',getattr(o,'ButterflAI_Loss',0),0,2)
  sigma=field('Conductivity · S/m',getattr(o,'ButterflAI_Sigma',0) or 5.8e7,1e-8,1e9)
  def refresh(value):
   er.setEnabled(value=='Dielectric');loss.setEnabled(er.isEnabled());sigma.setEnabled(value=='Conductor')
  kind.currentTextChanged.connect(refresh);refresh(kind.currentText())
  form.addRow(W.QLabel('Reference geometry stays in CAD and is excluded from simulation.'))
  buttons=W.QDialogButtonBox(W.QDialogButtonBox.Ok|W.QDialogButtonBox.Cancel)
  buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
  if dialog.exec():
   integrity.assign(items,kind.currentText(),er.value(),loss.value(),sigma.value())
   self.message(str(len(items))+' assignments updated.')
 def refresh_feeds(self):
  n=integrity.sync_ports(integrity.eligible(App.ActiveDocument),True)
  self.message(str(n)+' visible feed positions updated. Inspect both endpoints.')
 def verify(self):
  items=Gui.Selection.getSelection() or integrity.eligible(App.ActiveDocument)
  n,m,notes=integrity.check(items)
  self.message(f'CAD only · {n} bodies · {m} feeds. '+(' '.join(notes)+' ' if notes else '')+'Send to Studio to check conversion, excitation and mesh.')
 def visible(self):
  self.select();self.transfer()
 def goto(self,view):
  self.host.switch(True);self.host.js("window.butterNavigate("+json.dumps(view)+")")
 def transfer(self):
  items=Gui.Selection.getSelection()
  integrity.check(items)
  key=link.publish(items)
  self.host.switch(True);self.host.js("window.butterNavigate('snapshot',"+json.dumps(key)+","+json.dumps(App.ActiveDocument.Name)+")")


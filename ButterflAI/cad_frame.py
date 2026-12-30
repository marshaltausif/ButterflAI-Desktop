"""ButterflAI workspace around the existing native document and viewport."""
from PySide6 import QtCore as Q,QtWidgets as W,QtGui as G
import FreeCAD as App,FreeCADGui as Gui,Part
import cad_integrity as ci, cad_tools
from pathlib import Path

def plane_sketch(name,offset=0,edit=True):
 import Sketcher
 axes={'XY':(0,1,2),'YZ':(1,2,0),'ZX':(2,0,1)}
 i,j,k=axes[name]
 vecs=[App.Vector(1,0,0),App.Vector(0,1,0),App.Vector(0,0,1)]
 doc=App.ActiveDocument or App.newDocument('ButterflAI')
 if Gui.activeDocument().getInEdit():raise ValueError('Finish the active sketch before adding another.')
 with ci.change(doc,'Sketch on '+name):
  s=doc.addObject('Sketcher::SketchObject','Sketch'+name);s.Label='Sketch · '+name
  s.Placement=App.Placement(vecs[k]*float(offset),App.Rotation(vecs[i],vecs[j],vecs[k],'ZXY'))
 if edit:
  Gui.Selection.clearSelection();Gui.activateWorkbench('SketcherWorkbench');Gui.activeDocument().setEdit(s.Name)
 return s

def attach_face(obj,sub,edit=True):
 import Sketcher
 if not sub.startswith('Face') or not sub[4:].isdigit():raise ValueError('Select one flat face.')
 face=obj.Shape.getElement(sub)
 if not isinstance(face.Surface,Part.Plane):raise ValueError('Use a flat face for sketch attachment. For a curved surface use projection.')
 doc=obj.Document
 with ci.change(doc,'Sketch on face'):
  s=doc.addObject('Sketcher::SketchObject','FaceSketch')
  s.Label='Sketch on '+obj.Label
  attr='AttachmentSupport' if hasattr(s,'AttachmentSupport') else 'Support'
  setattr(s,attr,[(obj,sub)])
  s.MapMode='FlatFace'
  doc.recompute()
  if 'Invalid' in s.State or s.MapMode!='FlatFace':raise ValueError('Could not attach to this face.')
 Gui.Selection.clearSelection()
 if edit:
  Gui.activateWorkbench('SketcherWorkbench')
  Gui.activeDocument().setEdit(s.Name)
 return s

def sketch_on_face():
 refs=[(o.Object,t) for o in Gui.Selection.getSelectionEx() for t in o.SubElementNames if t.startswith('Face')]
 if len(refs)!=1:raise ValueError('Select one planar face in the model first.')
 if Gui.activeDocument().getInEdit():raise ValueError('Finish the current feature before starting another sketch.')
 return attach_face(*refs[0])

def dock(host,widget,place,name):
 d=W.QDockWidget(name,host);d.setObjectName('ButterflAI'+name)
 d.setAllowedAreas(place);d.setFeatures(W.QDockWidget.NoDockWidgetFeatures);d.setTitleBarWidget(W.QWidget())
 d.setWidget(widget);host.addDockWidget(place,d);d.hide()
 return d

def selection():
 return Gui.Selection.getSelection() if App.ActiveDocument else []

def set_dimension(o,k,val):
 if k not in dimensions(o):raise ValueError('Select an editable length or angle.')
 if dict(o.ExpressionEngine).get(k):raise ValueError('This dimension is expression driven. Change its variable instead.')
 with ci.change(o.Document,'Edit '+k):
  setattr(o,k,float(val));o.Document.recompute()
  if 'Invalid' in o.State or (hasattr(o,'Shape') and (o.Shape.isNull() or not o.Shape.isValid())):raise ValueError('Dimension produced an invalid feature.')
  if abs(float(getattr(o,k).Value)-val)>1e-6:raise ValueError('Dimension outside permitted range.')
  if any('Invalid' in child.State for child in o.InListRecursive):raise ValueError('The proposed change breaks a dependent feature.')

def dimensions(o):
 names=('Length','Width','Height','Radius','Radius1','Radius2','Radius3','Diameter','Angle','Angle1','Angle2','Angle3','Pitch','Size','Thickness','LengthFwd','LengthRev','Depth')
 return [k for k in names if k in o.PropertiesList and hasattr(getattr(o,k),'Value') and 'ReadOnly' not in o.getEditorMode(k)]

class Explorer(W.QWidget):
 def __init__(self,panel):
  super().__init__();self.panel=panel
  self.setAttribute(Q.Qt.WA_StyledBackground,True);self.setObjectName('bfExplorer');self.setMinimumWidth(180)
  self.setStyleSheet("""
   #bfExplorer{background:#f6f8fc} #bfExplorer QLabel{color:#173354;font:600 12px 'Segoe UI'}
   #bfExplorer QTreeWidget,#bfExplorer QLineEdit,#bfExplorer QDoubleSpinBox,#bfExplorer QComboBox,#bfExplorer QPushButton{background:#ffffff;color:#1b3658;border:1px solid #d7e1f0;border-radius:6px;font:12px 'Segoe UI';padding:5px}
   #bfExplorer QTreeWidget::item{height:29px;border-radius:4px}
   #bfExplorer QTreeWidget::item:selected{background:#deebff;color:#123d84}
   #bfExplorer QTreeWidget::item:hover,#bfExplorer QPushButton:hover{background:#ecf4ff}
   #bfExplorer QLabel#hint{color:#546b86;font:12px 'Segoe UI'}
  """)
  box=W.QVBoxLayout(self);box.setContentsMargins(10,12,10,10);box.setSpacing(7)
  self.name=W.QLabel('MODEL');self.name.setTextFormat(Q.Qt.PlainText);box.addWidget(self.name)
  self.query=W.QLineEdit();self.query.setPlaceholderText('Filter features');self.query.setClearButtonEnabled(True);box.addWidget(self.query)
  self.tree=W.QTreeWidget();self.tree.setHeaderHidden(True);self.tree.setHorizontalScrollBarPolicy(Q.Qt.ScrollBarAsNeeded)
  self.tree.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
  self.tree.setIndentation(13);box.addWidget(self.tree,1)
  self.tree.itemSelectionChanged.connect(lambda:panel.run(self.pick))
  self.tree.itemChanged.connect(lambda item,col:panel.run(lambda:self.visibility(item)))
  self.tree.itemDoubleClicked.connect(lambda item,col:panel.run(lambda:Gui.activeDocument().activeView().fitAll()))
  self.query.textChanged.connect(self.filter)
  box.addWidget(W.QLabel('SKETCH PLANE'))
  row=W.QHBoxLayout();box.addLayout(row)
  for k in ('XY','YZ','ZX'):
   btn=W.QPushButton(k);btn.setToolTip('Sketch on '+k+' at the offset below');row.addWidget(btn)
   btn.clicked.connect(lambda checked=False,key=k:panel.run(lambda:self.plane(key)))
  self.offset=W.QDoubleSpinBox();self.offset.setDecimals(4);self.offset.setRange(-1e5,1e5);self.offset.setSuffix(' mm');self.offset.setPrefix('Offset   ');box.addWidget(self.offset)
  coords=W.QPushButton('Draw by XYZ');box.addWidget(coords)
  import cad_path
  coords.clicked.connect(lambda checked=False:panel.run(lambda:cad_path.dialog(panel)))
  box.addWidget(W.QLabel('DIMENSIONS'))
  self.hint=W.QLabel('Choose a feature.');self.hint.setObjectName('hint');self.hint.setWordWrap(True);self.hint.setTextFormat(Q.Qt.PlainText);box.addWidget(self.hint)
  self.prop=W.QComboBox();box.addWidget(self.prop)
  self.val=W.QDoubleSpinBox();self.val.setDecimals(6);self.val.setRange(-1e6,1e6);self.val.setKeyboardTracking(False);box.addWidget(self.val)
  self.apply=W.QPushButton('Apply dimension');box.addWidget(self.apply)
  self.apply.clicked.connect(lambda:panel.run(self.edit));self.prop.currentIndexChanged.connect(self.read)
  self.prev=None;self.active=None;self.doc=None;self.items={};self.loading=False
 def plane(self,name):
  plane_sketch(name,self.offset.value());self.panel.frame.activate('Sketch')
 def current(self,item):
  if not item or not self.doc or self.doc is not App.ActiveDocument:return None
  return self.doc.getObject(item.data(0,Q.Qt.UserRole))
 def pick(self):
  if self.loading:return
  targets=[self.current(t) for t in self.tree.selectedItems()]
  if not all(targets):return
  Gui.Selection.clearSelection()
  for obj in targets:Gui.Selection.addSelection(obj)
  self.bind(targets)
 def visibility(self,item):
  if self.loading:return
  o=self.current(item)
  if o:o.Visibility=item.checkState(0)==Q.Qt.Checked
 def filter(self):
  query=self.query.text().strip().casefold()
  for t in self.items.values():t.setHidden(bool(query) and query not in t.toolTip(0).casefold())
 def bind(self,sel):
  o=sel[0] if len(sel)==1 else None
  self.active=o;self.prop.blockSignals(True);self.prop.clear()
  if o:self.prop.addItems(dimensions(o))
  self.prop.blockSignals(False)
  self.hint.setText(o.Label[:30]+' · '+o.TypeId.split('::')[-1] if o else 'Select one feature to edit.')
  self.read()
 def read(self,*_):
  k=self.prop.currentText();o=self.active
  self.prop.setEnabled(bool(k));self.val.setEnabled(bool(k));self.apply.setEnabled(bool(k))
  self.val.setSuffix('')
  if not k:self.val.setValue(0);return
  value=getattr(o,k);self.val.setValue(float(value.Value))
  self.val.setSuffix(' °' if k.startswith('Angle') else ' mm')
  expression=dict(o.ExpressionEngine).get(k)
  if expression:
   self.apply.setEnabled(False);self.val.setEnabled(False);self.hint.setText(k+' = '+str(expression))
 def edit(self):
  if not self.active or self.active.Document!=App.ActiveDocument or selection()!=[self.active]:raise ValueError('Select the feature again before applying.')
  set_dimension(self.active,self.prop.currentText(),self.val.value())
  self.read();self.panel.message('Model rebuilt. Update linked feeds before transfer.')
 def sync(self):
  doc=App.ActiveDocument
  if doc is None:
   self.tree.clear();self.prev=None;self.items={};self.bind([]);return
  self.name.setText('MODEL   /   '+doc.Label[:24])
  objects=[o for o in doc.Objects if hasattr(o,'Shape') or o.TypeId in ('App::VarSet','Spreadsheet::Sheet','App::Part')]
  state=[(o.Name,o.Label,ci.role(o)) for o in objects]
  sel=selection();refresh=self.doc is not doc or self.prev!=state
  self.loading=True
  try:
   if refresh:
    self.doc=doc;self.prev=state;self.tree.clear();self.items={}
    for o in objects:
     it=W.QTreeWidgetItem(self.tree,[o.Label])
     it.setData(0,Q.Qt.UserRole,o.Name)
     it.setToolTip(0,o.Label+' · '+o.TypeId+' · '+ci.role(o))
     it.setFlags(it.flags()|Q.Qt.ItemIsUserCheckable)
     icon=o.ViewObject.Icon if hasattr(o.ViewObject,'Icon') else None
     if isinstance(icon,G.QIcon):it.setIcon(0,icon)
     self.items[o.Name]=it
    self.filter()
   for o in objects:
    it=self.items[o.Name];it.setSelected(o in sel)
    it.setCheckState(0,Q.Qt.Checked if o.Visibility else Q.Qt.Unchecked)
   if refresh or self.active!=(sel[0] if len(sel)==1 else None):self.bind(sel)
  finally:self.loading=False

class Frame:
 def __init__(self,panel):
  self.panel=panel;self.host=panel.host.main
  self.explorer=Explorer(panel)
  self.left=dock(self.host,self.explorer,Q.Qt.LeftDockWidgetArea,'Model')
  bar=W.QWidget();bar.setObjectName('bfRibbon')
  bar.setStyleSheet("""
  #bfRibbon{background:#0c1e38;border-bottom:1px solid #2f4868}
  #bfRibbon QLabel{color:white;font:700 15px 'Segoe UI'}
  #bfRibbon QPushButton{background:transparent;color:#dfeaff;border:none;border-radius:5px;padding:7px 9px;font:600 12px 'Segoe UI'}
  #bfRibbon QPushButton:hover{background:#243f61}
  #bfRibbon QPushButton:checked{background:#244d80;color:#fff}
  #bfRibbon QPushButton#verifyPart{background:#155c62;color:#e1ffff}
  #bfRibbon QPushButton#toStudio{background:#2866df;color:white}
  """)
  v=W.QVBoxLayout(bar);v.setContentsMargins(10,6,10,6)
  h=W.QHBoxLayout();h.setSpacing(2);v.addLayout(h)
  logo=W.QLabel();logo.setPixmap(G.QIcon(str(Path(__file__).parent/'ButterflAI.ico')).pixmap(26,26));h.addWidget(logo)
  h.addWidget(W.QLabel(' ButterflAI   '));self.tabs={}
  def action(text,fn,style=''):
   b=W.QPushButton(text);b.setObjectName(style);b.clicked.connect(lambda checked=False:panel.run(fn));h.addWidget(b);return b
  for group in ['Model','Sketch','Constrain','Features','Draft','Arrange','Surface','Inspect']:
   b=action(group,lambda g=group:self.activate(g))
   b.setCheckable(True);self.tabs[group]=b
  h.addStretch(1)
  action('Sketch on face',self.face)
  action('Verify CAD',panel.verify,'verifyPart')
  action('Studio  →',lambda:panel.host.switch(True),'toStudio')
  panel.palette.pages.currentTextChanged.connect(self.mark)
  self.mark('Model')
  self.top=dock(self.host,bar,Q.Qt.TopDockWidgetArea,'Ribbon')
 def mark(self,name):
  for k,b in self.tabs.items():b.setChecked(k==name)
 def activate(self,name):
  self.panel.palette.search.clear();self.panel.palette.pages.setCurrentText(name);self.mark(name)
 def face(self):
  sketch_on_face();self.activate('Sketch')
 def display(self,on):
  self.top.setVisible(on);self.left.setVisible(on)
  if on:
   self.host.resizeDocks([self.left,self.panel],[214,274],Q.Qt.Horizontal)
   self.explorer.sync()


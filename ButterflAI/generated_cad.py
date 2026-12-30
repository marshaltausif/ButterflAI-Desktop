"""Native editable construction handoff. Only the validated operation tree crosses into CAD."""
import json, math
import FreeCAD as App, FreeCADGui as Gui, Part
from PySide6 import QtWidgets as W,QtCore as Q
import cad_commands as cc, cad_integrity as ci,construction
V=App.Vector
booleans={'cut':'Part::Cut','intersect':'Part::Common','union':'Part::Fuse'}

def compile_tree(model):
 return construction.compile_model(model,{},step='native')

def shape(p,children):
 t=p['type']
 if t=='polygon':
  k=p['normal']
  def vertex(x,y,z):return V(*[[z,x,y][(a-k)%3] for a in range(3)])
  points=[vertex(x,y,p['z']) for x,y in p['pts']]
  face=Part.Face(Part.makePolygon(points+points[:1]))
  return face.extrude(vertex(0,0,p['h'])) if p['h'] else face
 if t=='box':
  lo=list(map(min,p['a'],p['b']));hi=list(map(max,p['a'],p['b']))
  sizes=[b-a for a,b in zip(lo,hi)]
  if min(sizes)>0:return Part.makeBox(*sizes,V(*lo))
  k=sizes.index(0);i,j=(k+1)%3,(k+2)%3
  return shape(dict(type='polygon',normal=k,z=lo[k],h=0,pts=[[lo[i],lo[j]],[hi[i],lo[j]],[hi[i],hi[j]],[lo[i],hi[j]]]),[])
 if t=='port':return Part.makeLine(V(*p['a']),V(*p['b']))
 if t=='wire':
  pts=[V(*a) for a in p['pts']]
  if len(pts)>32:
   return Part.makePolygon(pts).makePipeShell([Part.Wire([Part.makeCircle(p['r'],pts[0],pts[1]-pts[0])])],True,False,1)
  parts=[Part.makeCylinder(p['r'],(b-a).Length,a,b-a) for a,b in zip(pts,pts[1:])]
  parts.extend(Part.makeSphere(p['r'],a) for a in pts[1:-1])
  return parts[0].multiFuse(parts[1:]).removeSplitter() if len(parts)>1 else parts[0]
 op,a=p['op'],p['args']
 if op=='sphere':return Part.makeSphere(a[3],V(*a[:3]))
 if op=='cone':return Part.makeCone(*a[3:],V(*a[:3]))
 s=children[0].Shape.copy()
 if op=='fillet':return s.makeFillet(a[0],s.Edges)
 if op=='chamfer':return s.makeChamfer(a[0],s.Edges)
 if op=='translate':s.translate(V(*a))
 elif op in ('mirror','rotate'):
  axis=V(*[int(i==a[0]) for i in range(3)])
  if op=='mirror':return s.mirror(axis*a[1],axis)
  s.rotate(V(*a[2:]),axis,a[1])
 else:raise ValueError('Unsupported operation '+op)
 return s

def walk(tree):
 rows=[]
 def visit(p):
  children=[visit(c) for c in p.get('children',[])]
  rows.append((p,children))
  if len(rows)>512:raise ValueError('Split this construction into smaller assemblies.')
  return len(rows)-1
 roots=[visit(p) for p in tree]
 return rows,roots

def rebuild(doc,model,holder=None):
 rows,roots=walk(compile_tree(model))
 if holder:
  saved=json.loads(holder.ButterflAI_Recipe)
  before,_=walk(compile_tree(saved['model']))
  if len(rows)!=len(before) or len(saved['names'])!=len(rows):raise ValueError('The feature count changed. Open a new CAD copy.')
 made=[]
 for i,(p,links) in enumerate(rows):
  children=[made[n] for n in links]
  op=p.get('op');t=p['type']
  if holder:
   o=doc.getObject(saved['names'][i])
   if o is None:raise ValueError('A generated feature was removed. Undo its removal first.')
   if p==before[i][0]:made.append(o);continue
  elif op in booleans:
   o=doc.addObject(booleans[op],'Operation')
   o.Base,o.Tool=children
   cc.material(o,p)
  elif t=='port':
   o=cc.build_part(doc,p)
  elif t=='cylinder':
   o=doc.addObject('Part::Cylinder','Rod');cc.material(o,p)
  else:
   o=doc.addObject('Part::Feature','Component');cc.material(o,p)
  if not holder:o.Label=p.get('name',op or t)
  if op in booleans:
   if o.Base!=children[0] or o.Tool!=children[1]:raise ValueError('Boolean dependencies changed. Undo the manual change before resizing.')
  elif t=='cylinder':
   a=V(*p['a']);direction=V(*p['b'])-a
   o.Height=direction.Length;o.Radius=p['r'];o.Placement=App.Placement(a,App.Rotation(V(0,0,1),direction))
  else:
   if children:doc.recompute()
   o.Shape=shape(p,children)
  if not holder:o.Visibility=i in roots
  made.append(o)
 doc.recompute()
 for i,o in enumerate(made):
  if not holder:o.Visibility=i in roots
  if 'Invalid' in o.State or o.Shape.isNull() or not o.Shape.isValid():raise ValueError('Invalid native feature: '+o.Label)
 if holder is None:
  holder=doc.addObject('App::VarSet','DesignInputs')
  holder.Label='Design inputs'
  holder.addProperty('App::PropertyString','ButterflAI_Recipe','ButterflAI')
  holder.setEditorMode('ButterflAI_Recipe',2)
 holder.ButterflAI_Recipe=json.dumps(dict(model=model,names=[o.Name for o in made]),allow_nan=False)
 doc.recompute()
 return len(made)

def create(d):
 model=d['construction']
 doc=App.newDocument('Generated')
 try:
  doc.Label=model['name'][:90]
  doc.Meta=dict(doc.Meta,ButterflAISimulation=json.dumps({k:d[k] for k in ('freq','res','steps','span','z0','boundary','meshPolicy') if k in d}))
  count=rebuild(doc,model)
  Gui.Selection.clearSelection()
  App.setActiveDocument(doc.Name)
  view=Gui.getDocument(doc.Name).activeView()
  view.viewAxonometric();view.fitAll()
  return dict(document=doc.Name,parts=count)
 except Exception:
  App.closeDocument(doc.Name)
  raise

def update(doc,name,value):
 holder=doc.getObject('DesignInputs')
 model=json.loads(holder.ButterflAI_Recipe)['model']
 var=next(v for v in model['variables'] if v['id']==name)
 if value==var['value']:return
 if var['low']==var['high']:var['low']=var['high']=value
 else:var['low']=min(value,var['low']);var['high']=max(value,var['high'])
 var['value']=value
 with ci.change(doc,'Change '+name):rebuild(doc,model,holder)
 Gui.getDocument(doc.Name).activeView().redraw()

class Inputs(W.QWidget):
 def __init__(self,panel):
  super().__init__(panel.widget());self.panel=panel;self.key=None
  layout=W.QVBoxLayout(self);layout.setContentsMargins(0,0,0,2)
  label=W.QLabel('DESIGN DIMENSIONS');label.setObjectName('section');layout.addWidget(label)
  self.pick=W.QComboBox();self.pick.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
  self.pick.setMinimumContentsLength(10);layout.addWidget(self.pick)
  row=W.QHBoxLayout();layout.addLayout(row)
  self.val=W.QDoubleSpinBox();self.val.setDecimals(7);self.val.setRange(-1e6,1e6);self.val.setKeyboardTracking(False)
  self.val.setMinimumWidth(80);self.val.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Fixed)
  self.val.setToolTip('Press Enter or Apply to rebuild. Undo restores the preceding edit.')
  row.addWidget(self.val,1)
  self.apply=W.QPushButton('Apply');self.apply.setObjectName('major');row.addWidget(self.apply)
  self.pick.currentIndexChanged.connect(self.read)
  self.apply.clicked.connect(self.commit)
  self.val.lineEdit().returnPressed.connect(self.commit)
  panel.widget().layout().insertWidget(0,self)
  self.hide()
  self.timer=Q.QTimer(self);self.timer.timeout.connect(self.sync);self.timer.start(450)
 def sync(self):
  doc=App.ActiveDocument;obj=doc.getObject('DesignInputs') if doc else None
  raw=getattr(obj,'ButterflAI_Recipe','')
  key=(doc.Name if doc else None,raw)
  if self.key==key:return
  prior=self.pick.currentData() if self.key and self.key[0]==key[0] else None
  self.key=key;self.hide()
  if not raw:return
  try:self.variables=json.loads(raw)['model']['variables']
  except Exception:return
  if not self.variables:return
  self.pick.blockSignals(True);self.pick.clear()
  for v in self.variables:self.pick.addItem(f"{v['id']}    {v['value']:.7g} {v['unit']}",v['id'])
  self.pick.setCurrentIndex(max(0,self.pick.findData(prior)));self.pick.blockSignals(False)
  self.read();self.show()
 def read(self,*args):
  if self.pick.currentIndex()<0:return
  v=self.variables[self.pick.currentIndex()]
  self.val.setSuffix(' '+v['unit']);self.val.setValue(v['value'])
  self.val.setSingleStep(.1 if abs(v['value'])<10 else 1)
 def commit(self,*args):
  if not self.isVisible() or not self.key:return
  doc=App.ActiveDocument
  if not doc or doc.Name!=self.key[0] or getattr(doc.getObject('DesignInputs'),'ButterflAI_Recipe','')!=self.key[1]:self.sync();return
  try:
   name=self.pick.currentData()
   self.panel.message('Rebuilding '+name+'…')
   update(doc,name,self.val.value())
   self.sync();self.panel.message(name+' updated. Verify the new geometry before simulation.')
  except Exception as exc:
   self.read();self.panel.message(str(exc),True)

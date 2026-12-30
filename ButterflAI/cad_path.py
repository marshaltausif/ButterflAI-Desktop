"""Precise 3-D centerlines, planar sheets and straight extrusions."""
import re,math
from PySide6 import QtWidgets as W
import FreeCAD as App,FreeCADGui as Gui,Part
from cad_integrity import change,prop
from cad_commands import material,build_part
V=App.Vector
def points(text):
 rows=[]
 for n,line in enumerate(text.strip().splitlines(),1):
  if not line.strip():continue
  try:a=[float(x) for x in re.split(r'[,;\s]+',line.strip())]
  except ValueError:raise ValueError('Enter three numbers on line '+str(n)+'.')
  if len(a)!=3 or any(not math.isfinite(x) or abs(x)>1e5 for x in a):raise ValueError('Check XYZ coordinates on line '+str(n)+'.')
  if rows and math.dist(rows[-1],a)<1e-7:raise ValueError('Repeated point on line '+str(n)+'.')
  rows.append(a)
 if not 2<=len(rows)<=256:raise ValueError('Use 2–256 positions.')
 return rows
def make(doc,kind,rows,size):
 if not math.isfinite(size) or size<=0:raise ValueError('Use a positive radius or thickness.')
 if kind not in ('Round wire','Sheet','Extruded profile'):raise ValueError('Choose a path type.')
 with change(doc,'Create '+kind):
  if kind=='Round wire':
   p=dict(type='wire',pts=rows,r=size,er=0)
   o=build_part(doc,p);doc.recompute()
   from freecad_link import remember
   remember(o,p)
  else:
   pts=[V(*v) for v in rows]
   if (pts[-1]-pts[0]).Length<1e-7:pts.pop()
   if len(pts)<3:raise ValueError('Use at least three distinct vertices for a profile.')
   wire=Part.makePolygon(pts+pts[:1])
   f=Part.Face(wire)
   if not isinstance(f.Surface,Part.Plane) or not f.isValid() or f.Area<1e-9:raise ValueError('Use a planar, non-intersecting profile.')
   n=f.normalAt(0,0)
   if any(abs(n.dot(p-pts[0]))>1e-7 for p in pts):raise ValueError('Profile points must lie in one plane.')
   base=doc.addObject('Part::Feature','Sheet')
   base.Shape=f
   if kind=='Sheet':o=base
   else:
    o=doc.addObject('Part::Extrusion','Profile')
    o.Base=base;o.DirMode='Custom';o.Dir=n;o.LengthFwd=size;o.Solid=True
    base.Visibility=False
   material(o,dict(er=0))
  o.Label=kind;doc.recompute()
  if o.Shape.isNull() or not o.Shape.isValid() or 'Invalid' in o.State:raise ValueError('The resulting body is invalid. Check the path and size.')
  if kind!='Sheet' and o.Shape.Volume<=1e-10:raise ValueError('No solid was produced.')
 return o
def dialog(panel):
 if not App.ActiveDocument:App.newDocument('ButterflAI')
 d=W.QDialog(panel);d.setWindowTitle('ButterflAI   /   Coordinate drawing');d.setMinimumWidth(410)
 layout=W.QVBoxLayout(d);kind=W.QComboBox();kind.addItems(['Round wire','Sheet','Extruded profile'])
 layout.addWidget(kind);layout.addWidget(W.QLabel('One X, Y, Z point per line  ·  mm'))
 coords=W.QPlainTextEdit();coords.setPlaceholderText('0, 0, 0\n12, 0, 0\n12, 6, 4');layout.addWidget(coords)
 row=W.QHBoxLayout();layout.addLayout(row)
 label=W.QLabel('Radius · mm');size=W.QDoubleSpinBox();size.setDecimals(6);size.setRange(.000001,1e4);size.setValue(.25)
 row.addWidget(label);row.addWidget(size)
 note=W.QLabel();note.setWordWrap(True);layout.addWidget(note)
 def mode(k):
  size.setEnabled(k!='Sheet');label.setText('Radius · mm' if k=='Round wire' else 'Thickness · mm')
  note.setText('The shape follows the positions in order.' if k=='Round wire' else 'Profiles close automatically. Use thickness for a tilted sheet in the solver.')
 kind.currentTextChanged.connect(mode);mode(kind.currentText())
 buttons=W.QDialogButtonBox(W.QDialogButtonBox.Cancel|W.QDialogButtonBox.Ok)
 buttons.button(W.QDialogButtonBox.Ok).setText('Create geometry')
 layout.addWidget(buttons)
 def build():
  try:
   o=make(App.ActiveDocument,kind.currentText(),points(coords.toPlainText()),size.value())
   Gui.Selection.clearSelection();Gui.Selection.addSelection(o);Gui.activeDocument().activeView().fitAll()
   panel.message(o.Label+' created. Use Material / role for dielectric or finite conductivity.')
   d.accept()
  except Exception as e:note.setText(str(e)[:200])
 buttons.rejected.connect(d.reject);buttons.accepted.connect(build);d.exec()


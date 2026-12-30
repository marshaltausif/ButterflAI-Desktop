"""Dimension-first construction with live coordinates, undo and explicit line semantics."""
from PySide6 import QtWidgets as W
import FreeCAD as App,FreeCADGui as Gui,Part
from cad_integrity import change,prop
from cad_commands import material
from cad_path import make

def create(kind,a,b,r=.25):
 doc=App.ActiveDocument or App.newDocument('ButterflAI')
 if Gui.activeDocument().getInEdit():raise ValueError('Finish the current sketch or feature first.')
 if kind=='Box':
  if min(b)<=0:raise ValueError('Box length, width and height must all be positive.')
  with change(doc,'Create solid box'):
   o=doc.addObject('Part::Box','Box')
   o.Length,o.Width,o.Height=b
   o.Placement=App.Placement(App.Vector(*a),App.Rotation())
   material(o,dict(er=0))
   doc.recompute()
   if not o.Shape.isValid() or o.Shape.Volume<=0:raise ValueError('Unable to form the solid.')
 elif kind=='Line':
  if a==b:raise ValueError('Choose two distinct endpoints.')
  with change(doc,'Draw reference line'):
   o=doc.addObject('Part::Feature','ReferenceLine')
   o.Shape=Part.makeLine(App.Vector(*a),App.Vector(*b))
   prop(o,'Reference','Bool',True);o.ViewObject.LineWidth=3;o.ViewObject.LineColor=(.35,.8,1.)
 elif kind=='Straight wire':
  if a==b:raise ValueError('Choose two distinct endpoints.')
  o=make(doc,'Round wire',[a,b],r)
 else:raise ValueError('Unknown shape.')
 Gui.Selection.clearSelection();Gui.Selection.addSelection(o)
 view=Gui.activeDocument().activeView();view.viewAxonometric();view.fitAll()
 return o

def dialog(panel,kind):
 doc=App.ActiveDocument or App.newDocument('ButterflAI')
 if Gui.activeDocument().getInEdit():raise ValueError('Finish the active sketch first.')
 d=W.QDialog(panel);d.setWindowTitle('ButterflAI  /  '+kind);d.setMinimumWidth(410)
 layout=W.QVBoxLayout(d)
 title=W.QLabel('Solid box' if kind=='Box' else 'Straight line')
 title.setStyleSheet('font-size:20px;font-weight:600');layout.addWidget(title)
 mode=W.QComboBox();mode.addItems(['Line','Straight wire'])
 if kind!='Box':layout.addWidget(mode)
 else:mode.hide()
 grid=W.QGridLayout();layout.addLayout(grid)
 start=max([o.Shape.BoundBox.XMax+2 for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull() and o.Visibility]+[0])
 def number(v):
  w=W.QDoubleSpinBox();w.setDecimals(5);w.setRange(-100000,100000);w.setValue(v);return w
 first=[number(v) for v in (start,0,0)]
 second=[number(v) for v in ((10,10,5) if kind=='Box' else (start+10,0,0))]
 for i,name in enumerate('XYZ'):
  grid.addWidget(W.QLabel(name+'  ·  mm'),0,i+1)
  grid.addWidget(first[i],1,i+1);grid.addWidget(second[i],2,i+1)
 grid.addWidget(W.QLabel('Origin' if kind=='Box' else 'Start'),1,0)
 grid.addWidget(W.QLabel('Size' if kind=='Box' else 'End'),2,0)
 rad=number(.25);rad.setMinimum(.00001);rad.setPrefix('Radius   ');rad.setSuffix(' mm');layout.addWidget(rad)
 label=W.QLabel();label.setWordWrap(True);layout.addWidget(label)
 def update(*_):
  wire=kind!='Box' and mode.currentIndex()==1;rad.setVisible(wire)
  label.setText('The origin defaults to 2 mm past existing geometry. Edit it for exact placement.' if kind=='Box' else 'A conducting wire has a radius and transfers to the solver.' if wire else 'A reference line stays in CAD. Select Straight wire for a conductor.')
 mode.currentIndexChanged.connect(update);update()
 actions=W.QDialogButtonBox(W.QDialogButtonBox.Ok|W.QDialogButtonBox.Cancel)
 actions.button(W.QDialogButtonBox.Ok).setText('Create '+kind.lower())
 layout.addWidget(actions)
 def accept():
  try:
   what=kind if kind=='Box' else mode.currentText()
   o=create(what,[x.value() for x in first],[x.value() for x in second],rad.value())
   panel.message(o.Label+' created and selected.');d.accept()
  except Exception as exc:label.setText(str(exc))
 actions.accepted.connect(accept);actions.rejected.connect(d.reject);d.exec()

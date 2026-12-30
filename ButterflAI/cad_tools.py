"""Native ButterflAI modeling palette. Only installed, allowlisted commands are invoked."""
from PySide6 import QtCore as Q, QtWidgets as W
import FreeCAD as App, FreeCADGui as Gui
# Ordered groups keep the most common commands accessible at laptop width.
groups={
 'Sketch':('SketcherWorkbench',[
 ('Sketch',['NewSketch','EditSketch','LeaveSketch','MapSketch','ValidateSketch']),
 ('Draw',['CreateLine','CreatePolyline','CreateRectangle','CreateCircle','CreateArc','CreateSlot','CreateBSpline','CreateEllipseByCenter','CreateRegularPolygon','CreatePoint']),
 ('Edit',['Trimming','Extend','CreateFillet','CreateChamfer','Offset','Projection','ToggleConstruction','Symmetry','Grid','Snap'])]),
 'Constrain':('SketcherWorkbench',[
 ('Size',['Dimension','ConstrainDistance','ConstrainDistanceX','ConstrainDistanceY','ConstrainAngle','ConstrainRadius','ConstrainDiameter']),
 ('Relation',['ConstrainCoincident','ConstrainPointOnObject','ConstrainHorizontal','ConstrainVertical','ConstrainPerpendicular','ConstrainParallel','ConstrainEqual','ConstrainTangent','ConstrainSymmetric','ConstrainLock']),
 ('Diagnose',['SelectElementsWithDoFs','SelectConflictingConstraints','SelectRedundantConstraints','ValidateSketch'])]),
 'Model':('PartWorkbench',[
 ('Primitive',['Box','Cylinder','Sphere','Cone','Torus','Tube','Primitives']),
 ('Build',['Extrude','Revolve','Sweep','Loft','MakeFace','MakeSolid','Thickness','Offset','Offset2D','RuledSurface']),
 ('Boolean',['Fuse','Cut','Common','XOR','BooleanFragments','SliceApart','Section']),
 ('Edges',['Fillet','Chamfer','Defeaturing','RefineShape','CheckGeometry'])]),
 'Features':('PartDesignWorkbench',[
 ('Body',['Body','NewSketch','Pad','Pocket','Hole','Revolution','Groove','Fillet','Chamfer','Thickness']),
 ('Paths',['AdditiveLoft','AdditivePipe','AdditiveHelix','SubtractiveLoft','SubtractivePipe','SubtractiveHelix']),
 ('Repeat',['LinearPattern','PolarPattern','Mirrored','MultiTransform']),
 ('Datum',['Plane','Point','Line','CoordinateSystem','SubShapeBinder'])]),
 'Draft':('DraftWorkbench',[
 ('Plane',['SelectPlane','ToggleGrid','ShowSnapBar']),
 ('Draw',['Line','Wire','Arc','BSpline','Rectangle','Circle','Ellipse','Polygon','Dimension']),
 ('Snap',['Snap_Endpoint','Snap_Midpoint','Snap_Center','Snap_Intersection','Snap_Perpendicular','Snap_Parallel','Snap_Angle','Snap_Grid','Snap_WorkingPlane','Snap_Lock']),
 ('Edit',['Move','Rotate','Scale','Offset','Trimex','Draft2Sketch'])]),
 'Arrange':('PartWorkbench',[
 ('Place',['Std_Transform','Mirror','Scale','EditAttachment','CoordinateSystem','DatumPlane','DatumLine','DatumPoint']),
 ('Array',['LinkArrayLinear','LinkArrayPolar','LinkArrayPath','LinkArrayPoint']),
 ('Group',['Compound','ExplodeCompound','SimpleCopy','TransformedCopy','Std_LinkMake'])]),
 'Surface':('SurfaceWorkbench',[
 ('Skin',['Filling','Sections','GeomFillSurface','ExtendFace','BlendCurve','CurveOnMesh'])]),
 'Inspect':('PartWorkbench',[
 ('Inspect',['Std_Measure','CheckGeometry','ShapeInfo','SectionCut','CrossSections','Std_ToggleClipPlane']),
 ('Pick',['FaceSelection','EdgeSelection','VertexSelection','RemoveSelectionGate']),
 ('Camera',['Std_ViewFitSelection','Std_ViewIsometric','Std_ViewTop','Std_ViewFront','Std_ViewRight','Std_ViewFitAll']),
 ('File',['Import','Export','Std_VarSet'])])
}
def cmd(page,name):
 return name if name.startswith('Std_') else groups[page][0].replace('Workbench','')+'_'+name
def label(name):
 import re
 names={'Fuse':'Unite','Cut':'Subtract','Common':'Intersect','XOR':'Exclusive or','LeaveSketch':'Finish sketch','NewSketch':'New sketch','Std_VarSet':'Variables','Std_Measure':'Measure','SelectElementsWithDoFs':'Underconstrained','Std_ViewFitAll':'Fit all','Std_ViewFitSelection':'Fit selected','RemoveSelectionGate':'Clear filter','MakeFace':'Make sheet','Primitives':'More shapes','CreateBSpline':'B-spline','SelectPlane':'Set plane','SelectConflictingConstraints':'Conflicts','SelectRedundantConstraints':'Redundant','AdditivePipe':'Additive sweep','SubtractivePipe':'Subtractive sweep'}
 if name in names:return names[name]
 s=re.sub('^(Create|Std_View|Std_|Constrain|Snap_|LinkArray)','',name)
 return re.sub('([a-z])([A-Z])',r'\1 \2',s).capitalize()
def execute(page,name):
 wb=groups[page][0];c=cmd(page,name)
 if not any(name in names for _,names in groups[page][1]):raise ValueError('Unknown CAD command.')
 if not App.ActiveDocument:App.newDocument('ButterflAI')
 editing=Gui.activeDocument().getInEdit()
 if editing and page not in ('Sketch','Constrain','Inspect'):raise ValueError('Finish the active sketch or feature before switching tools.')
 if not editing and Gui.activeWorkbench().name()!=wb:Gui.activateWorkbench(wb)
 if c not in Gui.listCommands():raise ValueError(label(name)+' is unavailable in this FreeCAD build.')
 command=Gui.Command.get(c)
 if command and not command.isActive():raise ValueError('Select the required geometry or open a sketch for '+label(name)+'.')
 Gui.runCommand(c,0)

class Palette(W.QWidget):
 def __init__(self,panel):
  super().__init__()
  self.panel=panel
  layout=W.QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(6)
  self.search=W.QLineEdit();self.search.setPlaceholderText('Find a CAD command')
  self.search.setClearButtonEnabled(True);layout.addWidget(self.search)
  self.pages=W.QComboBox();self.pages.addItems(list(groups));self.pages.setCurrentText('Model')
  layout.addWidget(self.pages)
  import cad_quick
  actions=W.QHBoxLayout()
  for name in ('Line','Box'):
   button=W.QPushButton('+ '+name)
   button.setObjectName('quick'+name)
   button.clicked.connect(lambda checked=False,key=name:panel.run(lambda:cad_quick.dialog(panel,key)))
   actions.addWidget(button)
  layout.addLayout(actions)
  body=W.QWidget();self.grid=W.QGridLayout(body);self.grid.setContentsMargins(0,0,5,3);self.grid.setSpacing(4)
  scroll=W.QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(body)
  scroll.setFrameShape(W.QFrame.NoFrame);scroll.setMinimumHeight(125)
  scroll.setHorizontalScrollBarPolicy(Q.Qt.ScrollBarAlwaysOff)
  layout.addWidget(scroll,1);self.scroll=scroll
  self.search.textChanged.connect(self.refresh);self.pages.currentTextChanged.connect(self.refresh)
  self.refresh()
 def refresh(self,*_):
  while self.grid.count():
   w=self.grid.takeAt(0).widget()
   if w:w.hide();w.deleteLater()
  keyword=self.search.text().strip().lower();row=0
  for page,(_,sections) in groups.items():
   if not keyword and page!=self.pages.currentText():continue
   for section,names in sections:
    found=[n for n in names if not keyword or keyword in (label(n)+' '+cmd(page,n)+' '+section+' '+page).lower()]
    if not found:continue
    title=W.QLabel((page+'  /  ' if keyword else '')+section.upper());title.setObjectName('section')
    self.grid.addWidget(title,row,0,1,2);row+=1
    for i,n in enumerate(found):
     b=W.QPushButton(label(n));b.setObjectName('tool');b.setToolTip(label(n)+'  ·  '+cmd(page,n));b.setProperty('command',cmd(page,n))
     b.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Fixed)
     if n=='Box' and page=='Model':
      import cad_quick
      b.clicked.connect(lambda checked=False:self.panel.run(lambda:cad_quick.dialog(self.panel,'Box')))
     else:b.clicked.connect(lambda checked=False,p=page,t=n:self.panel.run(lambda:execute(p,t)))
     self.grid.addWidget(b,row+i//2,i%2)
    row+=(len(found)+1)//2
  if not row:self.grid.addWidget(W.QLabel('No matching commands'),0,0,1,2)
  self.grid.setColumnStretch(0,1);self.grid.setColumnStretch(1,1);self.grid.setAlignment(Q.Qt.AlignTop)
  self.scroll.verticalScrollBar().setValue(0)


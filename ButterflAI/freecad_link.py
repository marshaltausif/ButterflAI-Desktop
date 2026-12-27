"""Runs in FreeCAD. Only explicitly selected solids and terminal markers leave the document."""
import FreeCAD as App, FreeCADGui as Gui, Part
from PySide import QtWidgets as W
from pathlib import Path
import time,json,uuid,os
ROOT=Path(__file__).resolve().parent/'exchange'
# Retain solver primitives only while the authoritative native shape is unchanged.
import hashlib
originals={}
def fingerprint(shape):
    return hashlib.sha256(shape.exportBrepToString().encode('utf8')).digest()
def remember(o,part):
    if part['type'] not in ('wire','cylinder','polygon'):return
    try:originals[(o.Document.Name,o.Name)]=(o,fingerprint(world(o)),part)
    except Exception:return
    if len(originals)>2048:originals.pop(next(iter(originals)))
def original(o,s):
    entry=originals.get((o.Document.Name,o.Name))
    if entry is None or entry[0] is not o:return None
    try:
        if fingerprint(s)!=entry[1]:return None
    except Exception:return None
    keys=['er','loss','sigma']
    if any(float(getattr(o,'ButterflAI_'+k.title(),0))!=float(entry[2].get(k,0)) for k in keys):return None
    return {k:v for k,v in entry[2].items() if k in ('type','pts','normal','z','h','a','b','r','er','loss','sigma')}
def world(o):
    shape=o.Shape.copy()
    shape.Placement=o.getGlobalPlacement().multiply(o.Placement.inverse()).multiply(shape.Placement)
    return shape
def publish(objects):
    if not 1<=len(objects)<=64:raise ValueError('Select 1–64 whole bodies and optional feed markers in the tree.')
    doc=objects[0].Document
    doc.recompute()
    key=time.strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]
    folder=ROOT/key
    folder.mkdir(parents=True)
    rows=[]
    for i,o in enumerate(objects):
        if o.Document!=doc or not hasattr(o,'Shape') or 'Invalid' in o.State:raise ValueError('Select valid final bodies from one document.')
        s=world(o)
        row=dict(name=o.Label,source=o.Name)
        exact=original(o,s)
        if exact:
            row.update(exact)
        elif getattr(o,'ButterflAI_Port',False):
            if len(s.Vertexes)!=2 or len(s.Edges)!=1:raise ValueError('A port must be one straight line')
            a,b=[[round(x,7) for x in v.Point] for v in s.Vertexes]
            if sum(x!=y for x,y in zip(a,b))!=1:raise ValueError('Use an axis-aligned port')
            row.update(type='port',a=a,b=b)
        elif not s.Solids and len(s.Faces)==1 and len(s.Wires)==1:
            if getattr(o,'ButterflAI_Er',0) or getattr(o,'ButterflAI_Sigma',0):raise ValueError('Thin faces must be PEC.')
            if not all(isinstance(e.Curve,Part.Line) for e in s.Edges):raise ValueError('Thicken curved sheets before exporting.')
            pts=[[round(x,7) for x in v.Point] for v in s.Wires[0].OrderedVertexes]
            lo=list(map(min,zip(*pts)));hi=list(map(max,zip(*pts)))
            if sum(a==b for a,b in zip(lo,hi))==1:
                k=next(i for i in range(3) if lo[i]==hi[i])
                row.update(type='polygon',pts=[[p[(k+1)%3],p[(k+2)%3]] for p in pts],z=lo[k],normal=k,h=0,er=0)
            else:raise ValueError('Thicken tilted sheets first.')
        else:
            if not s.isValid() or not s.Solids or s.Volume<=0 or len(s.Faces)!=sum(len(q.Faces) for q in s.Solids):raise ValueError(o.Label+' must contain only valid solids. Thicken sheets first.')
            s.exportStep(str(folder/(str(i)+'.step')))
            bb=s.BoundBox
            if (len(s.Solids)==1 and len(s.Faces)==6 and all(isinstance(f.Surface,Part.Plane) for f in s.Faces)
             and abs(bb.XLength*bb.YLength*bb.ZLength-s.Volume)<1e-7*max(1.e-8,s.Volume)):
                row.update(type='box',a=[round(x,7) for x in (bb.XMin,bb.YMin,bb.ZMin)],b=[round(x,7) for x in (bb.XMax,bb.YMax,bb.ZMax)],sigma=float(getattr(o,'ButterflAI_Sigma',0)),er=float(getattr(o,'ButterflAI_Er',0)),loss=float(getattr(o,'ButterflAI_Loss',0)))
            else:row.update(type='solid',sigma=float(getattr(o,'ButterflAI_Sigma',0)),volume=s.Volume,er=float(getattr(o,'ButterflAI_Er',0)),loss=float(getattr(o,'ButterflAI_Loss',0)))
        rows.append(row)
    if not any(x['type']!='port' for x in rows):raise ValueError('Select a solid too.')
    try:
        settings=json.loads(doc.Meta.get('ButterflAISimulation','{}'))
        if not isinstance(settings,dict):settings={}
    except Exception:settings={}
    temp=folder/'writing.json'
    temp.write_text(json.dumps(dict(key=key,document=doc.Label,parts=rows,settings=settings)),encoding='utf8')
    temp.rename(folder/'manifest.json')
    return key
def material():
    sel=Gui.Selection.getSelection()
    if not sel:raise ValueError('Select the body or bodies first.')
    er,ok=W.QInputDialog.getDouble(Gui.getMainWindow(),'ButterflAI','Relative permittivity (0 = PEC)',getattr(sel[0],'ButterflAI_Er',0.),0,100,5)
    if not ok:return
    if 0<er<1:raise ValueError('Use 0 or at least 1')
    loss=0.
    if er:
        loss,ok=W.QInputDialog.getDouble(Gui.getMainWindow(),'ButterflAI','Loss tangent',getattr(sel[0],'ButterflAI_Loss',0.),0,2,7)
        if not ok:return
    for o in sel:
        for k,v in [('ButterflAI_Er',er),('ButterflAI_Loss',loss)]:
            if k not in o.PropertiesList:o.addProperty('App::PropertyFloat',k,'ButterflAI')
            setattr(o,k,v)
def marker(a,b):
    if sum(abs(x-y)>1e-7 for x,y in zip(a,b))!=1:raise ValueError('Select two distinct vertices separated along X, Y or Z only.')
    o=App.ActiveDocument.addObject('Part::Feature','Feed')
    o.Shape=Part.makeLine(a,b)
    o.addProperty('App::PropertyBool','ButterflAI_Port','ButterflAI')
    o.ButterflAI_Port=True
    o.ViewObject.LineColor=(0.1,0.9,0.8);o.ViewObject.LineWidth=5
    App.ActiveDocument.recompute()
    return o
def feed():
    pts=[s.Point for row in Gui.Selection.getSelectionEx() for s in row.SubObjects if s.ShapeType=='Vertex']
    if len(pts)!=2:raise ValueError('Ctrl-select two vertices across a feed gap. The marker is a snapshot. Recreate after moving a terminal.')
    marker(*pts)
def send():
    key=publish(Gui.Selection.getSelection())
    if hasattr(Gui.getMainWindow(),'butterShell'):Gui.getMainWindow().butterShell.switch(True)
    W.QMessageBox.information(None,'ButterflAI','Snapshot '+key+' saved locally. In ButterflAI choose Model → Snapshots → Refresh. Save the editable FCStd separately.')
def install():
    main=Gui.getMainWindow()
    if getattr(main,'butterToolbar',None):
        main.butterToolbar.show();return
    bar=W.QToolBar('ButterflAI',main);bar.setObjectName('ButterflAILink')
    def invoke(fn):
        try:fn()
        except Exception as exc:W.QMessageBox.warning(main,'ButterflAI',str(exc))
    for name,fn in [('Assign EM material',material),('Feed from vertices',feed),('Send to ButterflAI',send)]:
        action=bar.addAction(name);action.triggered.connect(lambda checked=False,f=fn:invoke(f))
    main.addToolBar(bar);main.butterToolbar=bar;bar.show()


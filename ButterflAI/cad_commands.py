"""Strict geometry data to native FreeCAD objects. No model-generated code."""
import FreeCAD as App,FreeCADGui as Gui,Part,math
from freecad_link import marker,publish
V=App.Vector
def material(o,p):
 for key,value in [('ButterflAI_Er',p.get('er',0)),('ButterflAI_Loss',p.get('loss',0)),('ButterflAI_Sigma',p.get('sigma',0))]:
  o.addProperty('App::PropertyFloat',key,'ButterflAI');setattr(o,key,float(value))
 o.ViewObject.ShapeColor=(0.20,0.57,0.84) if o.ButterflAI_Er else (0.94,0.63,0.24)
 if o.ButterflAI_Er:o.ViewObject.Transparency=55
def build_part(doc,p):
 t=p['type']
 if t=='port':
  o=marker(V(*p['a']),V(*p['b']))
  if type(p.get('dcReturn')) is bool:
   o.addProperty('App::PropertyBool','ButterflAI_DCReturn','ButterflAI')
   o.ButterflAI_DCReturn=p['dcReturn']
  if p.get('symmetric'):
   o.addProperty('App::PropertyBool','ButterflAI_Symmetric','ButterflAI')
   o.ButterflAI_Symmetric=True
  return o
 if t=='box':
  a,b=p['a'],p['b']
  lo=[min(u,v) for u,v in zip(a,b)];size=[abs(u-v) for u,v in zip(a,b)]
  if min(size)==0:
   axis=size.index(0);i,j=[k for k in range(3) if k!=axis]
   pts=[]
   for m,n in [(0,0),(1,0),(1,1),(0,1)]:
    q=lo.copy();q[i]+=size[i]*m;q[j]+=size[j]*n;pts.append(V(*q))
   o=doc.addObject('Part::Feature','MetalSheet');o.Shape=Part.Face(Part.makePolygon(pts+pts[:1]))
  else:
   o=doc.addObject('Part::Box','Block');o.Length,o.Width,o.Height=size;o.Placement=App.Placement(V(*lo),App.Rotation())
 elif t=='cylinder':
  a=V(*p['a']);v=V(*p['b'])-a
  o=doc.addObject('Part::Cylinder','Rod');o.Radius=p['r'];o.Height=v.Length
  o.Placement=App.Placement(a,App.Rotation(V(0,0,1),v))
 elif t=='polygon':
  k=p.get('normal',2)
  def vertex(x,y,z):
   a=[0.,0.,0.];a[k]=z;a[(k+1)%3]=x;a[(k+2)%3]=y;return V(*a)
  pts=[vertex(x,y,p['z']) for x,y in p['pts']]
  face=Part.Face(Part.makePolygon(pts+pts[:1]))
  o=doc.addObject('Part::Feature','Profile');o.Shape=face.extrude(vertex(0,0,p['h'])) if p.get('h') else face
 elif t=='wire':
  pts=[V(*v) for v in p['pts']]
  if len(pts)>1024:raise ValueError('Use at most 1024 vertices per CAD wire.')
  o=doc.addObject('Part::Feature','BentWire')
  if len(pts)>32:
   spine=Part.makePolygon(pts)
   ring=Part.Wire([Part.makeCircle(p['r'],pts[0],pts[1]-pts[0])])
   o.Shape=spine.makePipeShell([ring],True,False,1)
  else:
   segments=[]
   for a,b in zip(pts,pts[1:]):
    v=b-a;segments.append(Part.makeCylinder(p['r'],v.Length,a,v))
   segments.extend(Part.makeSphere(p['r'],v) for v in pts[1:-1])
   o.Shape=segments[0].multiFuse(segments[1:]).removeSplitter() if len(segments)>1 else segments[0]
 else:raise ValueError('Unsupported part type')
 material(o,p)
 return o
def construct(d):
 if not 1<=len(d['objects'])<=64:raise ValueError('Send up to 64 native parts.')
 doc=App.newDocument('ButterflAI');doc.Label=str(d['name'])[:70]
 try:
  import json
  settings={k:d[k] for k in ('freq','res','steps','span','z0','boundary','meshPolicy') if k in d}
  settings.setdefault('boundary','open')
  doc.Meta=dict(doc.Meta,ButterflAISimulation=json.dumps(settings,allow_nan=False))
  made=[]
  for p in d['objects']:
   obj=build_part(doc,p);obj.Label=str(p.get('name',p['type']))[:70];made.append(obj)
  doc.recompute()
  for o in made:
   if o.Shape.isNull() or not o.Shape.isValid() or 'Invalid' in o.State:raise ValueError('CAD rejected '+o.Label)
  Gui.activeDocument().activeView().viewAxonometric();Gui.activeDocument().activeView().fitAll()
  Gui.Selection.clearSelection()
  from freecad_link import remember
  for obj,part in zip(made,d['objects']):remember(obj,part)
  key=publish(made)
  from freecad_link import ROOT
  doc.saveAs(str(ROOT/key/'Design.FCStd'))
  doc.Label=str(d['name'])[:70];doc.recompute();doc.save()
  return dict(key=key,parts=len(made),document=doc.Name)
 except Exception:
  App.closeDocument(doc.Name)
  raise


"""Native CAD semantics shared by the inspector and the exchange boundary."""
import math,contextlib
import FreeCAD as App, FreeCADGui as Gui, Part

@contextlib.contextmanager
def change(doc,title):
 if not doc: raise ValueError('Open a document first.')
 doc.openTransaction(title)
 try:
  yield
  doc.recompute()
  doc.commitTransaction()
 except Exception:
  doc.abortTransaction()
  doc.recompute()
  raise

def prop(o,key,kind,value):
 name='ButterflAI_'+key
 if name not in o.PropertiesList:o.addProperty('App::Property'+kind,name,'ButterflAI')
 setattr(o,name,value)

def assign(objects,kind,er=0,loss=0,sigma=0):
 if not objects:raise ValueError('Select one or more finished bodies.')
 if kind not in ('PEC','Dielectric','Conductor','Reference'):raise ValueError('Unknown simulation role.')
 vals=[float(x) for x in (er,loss,sigma)]
 if not all(math.isfinite(x) for x in vals):raise ValueError('Enter finite material properties.')
 if kind=='Dielectric' and not (1<=er<=100 and 0<=loss<=2):raise ValueError('Check permittivity and loss tangent.')
 if kind=='Conductor' and not 0<sigma<=1e9:raise ValueError('Use positive conductivity in S/m.')
 with change(objects[0].Document,'Assign simulation role'):
  for o in objects:
   if o.Document!=objects[0].Document or not hasattr(o,'Shape') or getattr(o,'ButterflAI_Port',False):raise ValueError('Choose whole bodies or sheets from the same document.')
   if kind in ('Conductor','Dielectric') and not o.Shape.Solids:raise ValueError('Use a solid with thickness for this material.')
   prop(o,'Reference','Bool',kind=='Reference')
   if kind=='Reference':continue
   for key,v in [('Er',er if kind=='Dielectric' else 0),('Loss',loss if kind=='Dielectric' else 0),('Sigma',sigma if kind=='Conductor' else 0)]:prop(o,key,'Float',float(v))
   o.ViewObject.ShapeColor={'PEC':(.94,.63,.24),'Conductor':(.79,.38,.16),'Dielectric':(.18,.57,.86)}[kind]
   o.ViewObject.Transparency=55 if kind=='Dielectric' else 0

def role(o):
 if getattr(o,'ButterflAI_Reference',False):return 'Reference'
 if getattr(o,'ButterflAI_Port',False):return 'Linked port' if hasattr(o,'ButterflAI_TerminalA') else 'Port'
 if getattr(o,'ButterflAI_Er',0):return 'Dielectric'
 if getattr(o,'ButterflAI_Sigma',0):return 'Conductor'
 return 'PEC' if hasattr(o,'ButterflAI_Er') else 'Default PEC'

def require_role(o):
 # Native booleans, patterns and dress-ups create a new feature without custom
 # properties. Never silently turn their dielectric or copper inputs into PEC.
 if role(o)!='Default PEC':return
 pending=list(o.OutList);seen=set()
 while pending:
  part=pending.pop()
  if part.Name in seen:continue
  seen.add(part.Name)
  r=role(part)
  if r in ('Dielectric','Conductor'):
   raise ValueError(o.Label+' has no assigned material after editing '+part.Label+'. Choose Material / role for the final body before sending.')
  if r=='Default PEC':pending.extend(part.OutList)

def eligible(doc):
 if not doc:raise ValueError('Create or open a CAD document.')
 return [o for o in doc.Objects if o.Visibility and not getattr(o,'ButterflAI_Reference',False)
         and hasattr(o,'Shape') and not o.Shape.isNull() and (o.Shape.Faces or getattr(o,'ButterflAI_Port',False))
         and not any(p.isDerivedFrom('PartDesign::Body') for p in o.InList if hasattr(p,'Group') and o in p.Group)]

def point(body,sub):
 from freecad_link import world
 if body is None or not sub.startswith('Vertex') or not sub[6:].isdigit():raise ValueError('Choose a vertex on a finished conductor.')
 if role(body) not in ('Default PEC','PEC','Conductor'):raise ValueError('A terminal must be on a modeled conductor.')
 v=world(body).getElement(sub)
 if v is None or v.isNull():raise ValueError('Terminal reference lost. Pick both vertices again.')
 return v.Point

def link_port(pairs):
 from freecad_link import marker
 if len(pairs)!=2:raise ValueError('Ctrl-select two vertices on the final conductors across the gap.')
 doc=pairs[0][0].Document
 if any(o.Document!=doc for o,s in pairs):raise ValueError('Use one document.')
 with change(doc,'Create linked port'):
  p=marker(*(point(o,s) for o,s in pairs))
  for suffix,(o,s) in zip('AB',pairs):prop(p,'Terminal'+suffix,'LinkSub',(o,[s]))
 return p

def endpoints(o,objects=None):
 out=[]
 for suffix in 'AB':
  link=getattr(o,'ButterflAI_Terminal'+suffix,None)
  if not link or not link[0] or len(link[1])!=1:raise ValueError(o.Label+' lost a terminal. Pick both vertices again.')
  body,subs=link
  if objects is not None and body not in objects:raise ValueError('Include '+body.Label+' with '+o.Label+' in the selection.')
  out.append(point(body,subs[0]))
 if sum(abs(x-y)>1e-7 for x,y in zip(*out))!=1:raise ValueError(o.Label+' must span a nonzero gap along X, Y or Z.')
 return out

def sync_ports(objects,apply=False):
 from freecad_link import world
 changes=[]
 for p in objects:
  if not hasattr(p,'ButterflAI_TerminalA'):continue
  pts=endpoints(p,objects)
  actual=world(p).Vertexes
  if len(actual)!=2 or any((v.Point-q).Length>1e-7 for v,q in zip(actual,pts)):changes.append((p,pts))
 if not changes:return 0
 if not apply:raise ValueError('Feed geometry changed. Use Update feeds, inspect the new gap and verify again.')
 with change(changes[0][0].Document,'Update linked feeds'):
  for p,pts in changes:
   inv=p.getGlobalPlacement().inverse()
   place=p.Placement
   p.Shape=Part.makeLine(*[inv.multVec(v) for v in pts])
   p.Placement=place
 sync_ports(objects)
 return len(changes)

def check(objects):
 from freecad_link import world
 if not objects:raise ValueError('Select final solids, PEC sheets and ports first.')
 doc=objects[0].Document;doc.recompute()
 if len(objects)>64:raise ValueError('A native transfer supports up to 64 bodies including feeds.')
 sync_ports(objects)
 metals=[];feeds=[];notes=[];shapes=[]
 for o in objects:
  if o.Document!=doc or not hasattr(o,'Shape') or 'Invalid' in o.State:raise ValueError('Choose valid finished parts in a single document.')
  require_role(o)
  r=role(o)
  if r=='Reference':raise ValueError('Exclude reference geometry '+o.Label+' from the transfer.')
  s=world(o)
  if s.isNull() or not s.isValid():raise ValueError('Repair '+o.Label+' using Check geometry.')
  if getattr(o,'ButterflAI_Port',False):
   if len(s.Vertexes)!=2 or len(s.Edges)!=1 or not isinstance(s.Edges[0].Curve,Part.Line):raise ValueError('A feed must be a single straight edge.')
   feeds.append((o,s));continue
  if not s.Solids:
   if len(s.Faces)!=1 or not isinstance(s.Faces[0].Surface,Part.Plane) or max(map(abs,s.Faces[0].normalAt(0,0)))<1-1e-10:raise ValueError(o.Label+' needs thickness before EM transfer.')
   if r not in ('PEC','Default PEC'):raise ValueError('Use a volume for '+o.Label+'.')
  if r!='Dielectric':metals.append((o,s))
  if r=='Default PEC':notes.append(o.Label+' uses default PEC.')
  shapes.append((o,s))
 if not shapes:raise ValueError('Select at least one solid or PEC sheet.')
 if not feeds:notes.append('Geometry only. Add a feed to simulate.')
 for o,s in feeds:
  a,b=(v.Point for v in s.Vertexes)
  if sum(abs(x-y)>1e-7 for x,y in zip(a,b))!=1:raise ValueError(o.Label+' must follow one global axis.')
  terminals=[a,b]
  if getattr(o,'ButterflAI_Symmetric',False):terminals.append(b+(b-a))
  for pos,v in enumerate(terminals):
   if not any(solid.distToShape(Part.Vertex(v))[0]<1e-6 for _,solid in metals):
    raise ValueError(o.Label+' terminal '+str(pos+1)+' is off metal. Select both conductors.')
  for conductor,solid in metals:
   if not s.BoundBox.intersect(solid.BoundBox):continue
   common=solid.common(s)
   if not common.isNull() and common.Length>1e-6:raise ValueError(o.Label+' runs through '+conductor.Label+'. Leave a clear feed gap.')
 return len(shapes),len(feeds),notes


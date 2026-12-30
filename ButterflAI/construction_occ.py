"""Isolated OpenCascade evaluation of trusted, compiled operation data in mm."""
import json,base64,math
from pathlib import Path
import solid
import numpy as np
import cadquery as cq
from cadmesh import strips,ResolutionLimit
V=cq.Vector
def profile(points):
 return cq.Wire.makePolygon([V(*p) for p in points],close=True)
def part(o):
 t=o['type']
 if t=='box':
  a,b=o['a'],o['b'];lo=list(map(min,a,b));s=[abs(x-y) for x,y in zip(a,b)]
  if all(s):return cq.Solid.makeBox(*s,V(*lo))
  i,j=[k for k in range(3) if s[k]]
  pts=[]
  for u,v in [(0,0),(1,0),(1,1),(0,1)]:
   pt=lo[:];pt[i]+=s[i]*u;pt[j]+=s[j]*v;pts.append(pt)
  return cq.Face.makeFromWires(profile(pts))
 if t=='polygon':
  k=o['normal'];pts=[[[o['z'],x,y][(axis-k)%3] for axis in range(3)] for x,y in o['pts']]
  w=profile(pts)
  if not o['h']:return cq.Face.makeFromWires(w)
  return cq.Solid.extrudeLinear(w,[],V(*[o['h'] if i==k else 0 for i in range(3)]))
 if t in ('wire','cylinder'):
  pts=o['pts'] if t=='wire' else [o['a'],o['b']]
  shapes=[]
  for a,b in zip(pts,pts[1:]):
   v=V(*b)-V(*a)
   shapes.append(cq.Solid.makeCylinder(o['r'],v.Length,V(*a),v.normalized()))
  shapes.extend(cq.Solid.makeSphere(o['r'],V(*pt),angleDegrees1=-90) for pt in pts[1:-1])
  return shapes[0] if len(shapes)==1 else cq.Compound.makeCompound(shapes)
 k=o['op'];v=o['args']
 if k=='sphere':return cq.Solid.makeSphere(v[3],V(*v[:3]),angleDegrees1=-90)
 if k=='cone':return cq.Solid.makeCone(*v[3:],V(*v[:3]))
 shapes=[part(c) for c in o['children']]
 a=shapes[0]
 if k=='translate':return a.translate(V(*v))
 if k in ('mirror','rotate'):
  axis=V(*[int(i==v[0]) for i in range(3)])
  if k=='mirror':return a.mirror(axis,axis*v[1])
  center=V(*v[2:])
  return a.rotate(center,center+axis,v[1])
 if k in ('fillet','chamfer'):
  solidparts=a.Solids()
  if len(solidparts)!=1:raise ValueError('Edge treatment requires exactly one solid')
  x=solidparts[0]
  return x.fillet(v[0],x.Edges()) if k=='fillet' else x.chamfer(v[0],None,x.Edges())
 b=shapes[1]
 out={'cut':a.cut,'intersect':a.intersect,'union':a.fuse}[k](b).clean()
 measure=lambda obj:obj.Volume() if obj.Solids() else obj.Area()
 if k=='cut' and math.isclose(measure(out),measure(a),abs_tol=1e-9,rel_tol=1e-9):raise ValueError('Subtraction missed the selected body.')
 if not out.isValid() or not out.Faces() or measure(out)<1e-10:raise ValueError('Invalid or empty Boolean output')
 return out
def approximate(shape,p,pitch):
 sheet=not shape.Solids()
 holes=0
 if sheet:
  faces=shape.Faces();holes=sum(len(face.innerWires()) for face in faces)
  bb=shape.BoundingBox()
  axis=next((k for k,a in enumerate((bb.xlen,bb.ylen,bb.zlen)) if a<1e-6),None)
  if axis is None:raise ValueError('Tilted sheets need thickness before simulation.')
  z=round([bb.xmin,bb.ymin,bb.zmin][axis],7)
  vec=V(*[.01 if j==axis else 0 for j in range(3)])
  thickness=.01
  shape=cq.Compound.makeCompound([cq.Solid.extrudeLinear(f.outerWire(),f.innerWires(),vec) for f in faces])
  pitch=max(pitch,.011)
 true=shape.Volume()
 if true<=1e-12:raise ValueError('Body has no volume.')
 v,tri=shape.tessellate(pitch/12,.10)
 boxes,filled=strips(np.array([pt.toTuple() for pt in v]),tri,pitch)
 err=100*(filled/true-1)
 if abs(err)>3:raise ResolutionLimit(f'{p["name"]} changed by {err:.2f}%. Reduce CAD pitch.')
 if sheet:
  from scipy.ndimage import label
  dims=[i for i in range(3) if i!=axis]
  lines=[sorted({b[e][j] for b in boxes for e in ('a','b')}) for j in dims]
  mask=np.zeros([len(x)+1 for x in lines],dtype=bool)
  for b in boxes:
   b['a'][axis]=b['b'][axis]=z
   mask[tuple(slice(xs.index(b['a'][j])+1,xs.index(b['b'][j])+1) for j,xs in zip(dims,lines))]=True
  if label(mask)[1]!=len(faces) or label(~mask)[1]-1!=holes:raise ValueError('Cutouts or conductive paths lost. Use a finer CAD pitch.')
 for b in boxes:b.update(name=p['name'],er=p['er'],loss=p['loss'],operationId=p['operationId'])
 return boxes,dict(id=p['operationId'],strips=len(boxes),error=err,measure='area' if sheet else 'volume',holes=holes)
def inspect_solid(tree,shapes):
 # Use B-rep distances before tessellation. This is not a solver check.
 conductors=[shape for obj,shape in zip((x for x in tree if x['type']!='port'),shapes) if not obj.get('er')]
 mesh=[];contacts=[]
 for shape in shapes:
  pts,faces=shape.tessellate(.035,.12)
  if len(faces)>85000 or len(mesh)+9*len(faces)>900000:raise ValueError('Preview exceeds 100000 triangles.')
  for face in faces:
   for i in face:mesh.extend(round(x,7) for x in pts[i].toTuple())
 for port in (x for x in tree if x['type']=='port'):
  a,b=port['a'],port['b']
  if not conductors or sum(i!=j for i,j in zip(a,b))!=1:raise ValueError('Invalid terminal geometry.')
  for pt in (a,b):
   v=cq.Vertex.makeVertex(*pt)
   if min(s.distance(v) for s in conductors)>1e-5:raise ValueError('Terminal misses the CAD surface on '+port['name'])
  u=V(*a);v=V(*b);delta=v-u
  mid=cq.Edge.makeLine(u+delta*.0001,v-delta*.0001)
  if any(s.distance(mid)<1e-7 for s in conductors):raise ValueError('Metal in the port gap on '+port['name'])
  contacts.append(dict(name=port['name'],a=a,b=b,gap=delta.Length))
 return dict(triangles=mesh,ports=contacts,solids=sum(len(s.Solids()) for s in shapes))
def run(data):
 objects=[];stats=[];shapes=[]
 for p in data['tree']:
  if p['type']=='port' or not data['step'] and p['type']!='csg':objects.append(p);continue
  shape=part(p)
  if not shape.isValid():raise ValueError('Invalid solid '+p['name'])
  shapes.append(shape)
 if not data['step']:
  try:
   for shape,p in zip(shapes,(p for p in data['tree'] if p['type']=='csg')):
    boxes,stat=approximate(shape,p,data['pitch']);objects+=boxes;stats.append(stat)
   # Preserve the original construction and material priority order.
   rank={p['operationId']:i for i,p in enumerate(data['tree'])}
   objects.sort(key=lambda p:rank[p['operationId']])
  except ResolutionLimit as e:
   if not data.get('allowReview'):raise
   it=iter(shapes)
   shapes=[next(it) if p['type']=='csg' else part(p) for p in data['tree'] if p['type']!='port']
   if not all(s.isValid() for s in shapes):raise ValueError('Invalid CAD topology.')
   data['step']='review'
   data['blocked']=str(e)
 if data['step']:
  if not shapes:raise ValueError('Nothing to export')
  cq.exporters.export(cq.Compound.makeCompound(shapes),'model.step')
  review=inspect_solid(data['tree'],shapes) if data['step']=='review' else {}
  return dict(step=base64.b64encode(Path('model.step').read_bytes()).decode(),count=len(shapes),blocked=data.get('blocked'),**review)
 return dict(objects=objects,stats=stats)
if __name__=='__main__':Path('out.json').write_text(json.dumps(run(json.loads(Path('input.json').read_text()))))


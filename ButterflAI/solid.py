"""Restricted data recipes. Runs in a separate CadQuery process."""
import sys,json,base64,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'cad'))
import cadquery as cq
import numpy as np

def export_project(d):
    shapes=[]
    def cyl(a,b,r):
        v=cq.Vector(*b)-cq.Vector(*a)
        if v.Length>1e-9:shapes.append(cq.Solid.makeCylinder(r,v.Length,cq.Vector(*a),v.normalized()))
    def poly(pts,height=0,axis=2):
        wire=cq.Wire.makePolygon([cq.Vector(*p) for p in pts],close=True)
        if height:shapes.append(cq.Solid.extrudeLinear(wire,[],cq.Vector(*[height if i==axis else 0 for i in range(3)])))
        else:shapes.append(cq.Face.makeFromWires(wire))
    for o in d['objects']:
        k=o['type']
        if k=='port':continue
        if k=='wire':
            for a,b in zip(o['pts'],o['pts'][1:]):cyl(a,b,o['r'])
        if k=='cylinder':cyl(o['a'],o['b'],o['r'])
        if k=='polygon':
            axis=o.get('normal',2)
            poly([[[o['z'],x,y][(i-axis)%3] for i in range(3)] for x,y in o['pts']],o['h'],axis)
        if k=='box':
            base=list(map(min,o['a'],o['b']))
            sides=[abs(x-y) for x,y in zip(o['a'],o['b'])]
            if all(sides):shapes.append(cq.Solid.makeBox(*sides,cq.Vector(*base)))
            else:
                i,j=[i for i,n in enumerate(sides) if n]
                pts=[]
                for u,v in [(0,0),(1,0),(1,1),(0,1)]:
                    q=base.copy();q[i]+=u*sides[i];q[j]+=v*sides[j];pts.append(q)
                poly(pts)
        if len(shapes)>4000:raise ValueError('Too many segments for interactive export')
    if not shapes:raise ValueError('Add a physical part first')
    model=cq.Compound.makeCompound(shapes)
    if not model.isValid():raise ValueError('OpenCascade rejected geometry')
    cq.exporters.export(model,'assembly.step')
    return dict(step=base64.b64encode(Path('assembly.step').read_bytes()).decode(),count=len(shapes))

def make(spec):
    if 'assembly' in spec:return export_project(spec['assembly'])
    result=None
    from dimensions import resolve
    ops=resolve(dict(project={},variables=spec.get('variables',''),_cad=spec['operations'],_internal=True)) if spec['operations'] else []
    copies=1
    if not 1<=len(ops)<=40:raise ValueError('Use 1–40 operations')
    for op in ops:
        kind=op['shape']
        wp=cq.Workplane('XY')
        if kind in ('array','radial','copies'):
            copies*=len(op['offsets'])+1 if kind=='copies' else int(op['count'])
            if copies>64 or copies<1:raise ValueError('Use up to 64 copies')
        if kind=='translate':result=result.translate(tuple(op['vector']));continue
        if kind=='rotate':result=result.rotate(tuple(op['start']),tuple(op['end']),op['angle']);continue
        if kind=='scale':
            if op['factor']<=0:raise ValueError('Use a positive scale')
            result=wp.newObject([s.scale(op['factor']) for s in result.vals()]);continue
        if kind=='radial':
            n=int(op['count']);seed=result
            for k in range(1,n):result=result.union(seed.rotate(tuple(op['start']),tuple(op['end']),360*k/n))
            continue
        if kind=='copies':
            seed=result
            for v in op['offsets']:result=result.union(seed.translate(tuple(v)))
            continue
        if kind=='chamfer':result=result.edges().chamfer(op['length']);continue
        if kind=='shell':
            if op['face'] not in ['>Z','<Z','>Y','<Y','>X','<X']:raise ValueError('Choose an axis face')
            result=result.faces(op['face']).shell(op['thickness']);continue
        if kind=='split':
            result=result.workplane(offset=op['z']).split(keepTop=op['top'],keepBottom=not op['top']);continue
        if kind=='fillet':
            result=result.edges().fillet(float(op['radius']));continue
        if kind=='mirror':
            result=result.mirror(op['plane'],union=bool(op.get('union')));continue
        if kind=='array':
            seed=result
            n=int(op['count'])
            if not 2<=n<=12:raise ValueError('Array count 2–12')
            for k in range(1,n):result=result.union(seed.translate(tuple(k*v for v in op['pitch'])))
            continue
        if kind=='box':part=wp.box(*op['size'])
        elif kind=='sphere':part=wp.sphere(op['radius'])
        elif kind=='cone':part=wp.newObject([cq.Solid.makeCone(op['base'],op['tip'],op['height'])])
        elif kind=='torus':part=wp.newObject([cq.Solid.makeTorus(op['major'],op['minor'])])
        elif kind=='prism':
            if not 3<=int(op['sides'])<=128:raise ValueError('Choose 3–128 sides')
            part=wp.polygon(int(op['sides']),op['diameter']).extrude(op['height'])
        elif kind=='ellipse':part=wp.ellipse(*op['radii']).extrude(op['height'])
        elif kind=='loft':
            sections=op['sections']
            if not 2<=len(sections)<=12:raise ValueError('Use 2 to 12 sections')
            z=0
            for level,pts in sections:
                wp=wp.workplane(offset=level-z).polyline([tuple(p) for p in pts]).close()
                z=level
            part=wp.loft(ruled=bool(op.get('ruled')))
        elif kind=='sketch':
            wp=wp.moveTo(*op['start'])
            for cmd,*args in op['path']:
                if cmd=='line':wp=wp.lineTo(*args)
                elif cmd=='arc':wp=wp.threePointArc(tuple(args[0]),tuple(args[1]))
                elif cmd=='spline':wp=wp.spline([tuple(p) for p in args],includeCurrent=True)
                else:raise ValueError('Unknown sketch segment')
            part=wp.close().extrude(op['height'])
        elif kind=='cylinder':part=wp.circle(op['radius']).extrude(op['height'])
        elif kind=='profile':part=wp.polyline([tuple(x) for x in op['points']]).close().extrude(op['height'])
        elif kind=='revolve':part=cq.Workplane('XZ').polyline([tuple(x) for x in op['points']]).close().revolve(op.get('angle',360),(0,0),(0,1))
        elif kind=='sweep':
            path=cq.Workplane('XZ').spline([tuple(x) for x in op['points']])
            part=wp.circle(op['radius']).sweep(path)
        elif kind=='step':
            Path('input.step').write_bytes(base64.b64decode(spec['step'],validate=True))
            part=cq.importers.importStep('input.step')
        else:raise ValueError('Unknown solid operation')
        part=part.translate(tuple(op.get('offset',[0,0,0])))
        if result is None:result=part
        else:result={'cut':result.cut,'union':result.union,'intersect':result.intersect}[op.get('op','union')](part)
    shape=cq.Compound.makeCompound(result.vals())
    if not shape.isValid() or shape.Volume()<=0:raise ValueError('Solid invalid or empty')
    cq.exporters.export(result,'part.step')
    # Ray crossings on tessellated solid, merged along x. All coordinates in mm.
    step=float(spec.get('pitch',1))
    if not .001<=step<=1000:raise ValueError('Invalid pitch')
    verts,faces=shape.tessellate(step/10,.12)
    v=np.array([p.toTuple() for p in verts])
    lo=v.min(axis=0);hi=v.max(axis=0)
    size=np.ceil((hi-lo)/step).astype(int)
    if max(size)>200 or len(faces)>100000:raise ValueError('Increase pitch or simplify part')
    h=(hi-lo)/size;lines={}
    for tri in faces:
        a,b,c=(v[list(tri)]-lo)/h
        u=b-a;w=c-a;det=u[1]*w[2]-u[2]*w[1]
        if abs(det)<1e-10:continue
        for y in range(max(0,int(min(a[1],b[1],c[1]))),min(size[1],int(max(a[1],b[1],c[1]))+1)):
            for z in range(max(0,int(min(a[2],b[2],c[2]))),min(size[2],int(max(a[2],b[2],c[2]))+1)):
                r=y+.50000013-a[1];s=z+.50000023-a[2]
                j=(r*w[2]-s*w[1])/det;k=(s*u[1]-r*u[2])/det
                if j>=0 and k>=0 and j+k<=1:lines.setdefault((y,z),[]).append(round(float(a[0]+j*u[0]+k*w[0]),8))
    boxes=[]
    for (y,z),hits in lines.items():
        hits=sorted(set(hits))
        if len(hits)%2:raise ValueError('Ambiguous surface. Change pitch.')
        for l,r in zip(hits[::2],hits[1::2]):
            if round(l)>=round(r):continue
            boxes.append(dict(type='box',name='Solid '+str(len(boxes)+1),er=0,a=(lo+h*[round(l),y,z]).round(7).tolist(),b=(lo+h*[round(r),y+1,z+1]).round(7).tolist()))
    for axis in (1,2):
        grouped={}
        for o in boxes:
            key=tuple(o[k][i] for k in ('a','b') for i in range(3) if i!=axis)
            grouped.setdefault(key,[]).append(o)
        boxes=[]
        for items in grouped.values():
            last=None
            for o in sorted(items,key=lambda b:b['a'][axis]):
                if last and last['b'][axis]==o['a'][axis]:last['b'][axis]=o['b'][axis]
                else:boxes.append(o);last=o
    if not 1<=len(boxes)<=1100:raise ValueError('Adjust pitch. Need 1–1100 solver strips.')
    stripVolume=sum(math.prod(b-a for a,b in zip(o['a'],o['b'])) for o in boxes)
    return dict(stripVolume=stripVolume,objects=boxes,volume=shape.Volume(),step=base64.b64encode(Path('part.step').read_bytes()).decode())
if __name__=='__main__':
    Path('part.json').write_text(json.dumps(make(json.loads(Path('request.json').read_text()))))


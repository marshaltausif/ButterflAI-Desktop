"""Aether geometry compiler and frequency-domain voltage/current extraction."""
import outline
import math,cmath,xml.etree.ElementTree as ET
from pathlib import Path
from math import pi,ceil,sqrt,prod
def need(ok,msg):
    if not ok: raise ValueError(msg)
def num(x,lo=-1e6,hi=1e6):
    need(type(x) in (int,float) and lo<=x<=hi,'Expected a finite number in [%g,%g]'%(lo,hi))
    return x
def point(v,n=3):
    need(isinstance(v,list) and len(v)==n,'Invalid coordinate')
    return [num(x) for x in v]
def tag(node,kind,**attrs):
    return ET.SubElement(node,kind,{k:str(v) for k,v in attrs.items()})
def ends(b,p,q):
    for name,r in [('P1',p),('P2',q)]:tag(b,name,**dict(zip('XYZ',r)))
import checks
def build(d,*,geometry_only=False):
    if 'construction' in d:
        from construction import check as check_construction
        check_construction(d)
    if any('formulas' in o for o in d['objects']):
        import dimensions
        objs=d['objects']
        linked=dimensions.resolve(dict(project=d,variables=d.get('variables',''),selected=0,formulas=objs[0].get('formulas',{})))['project']
        for left,right in zip(objs,linked['objects']):
            for field in left.get('formulas',{}):
                need(left[field]==right[field],'Stale parametric part: '+left['name']+'. Reapply dimensions or detach its formulas.')
    curves=[];axes=[]
    f=num(d['freq'],.01,300)
    span=num(d['span'],.1,.85)
    res=num(d['res'],10,90)
    steps=int(num(d['steps'],500,100000))
    need(steps==d['steps'],'Use an integer step limit')
    need(d.get('boundary','open') in ['open','closed'],'Unknown boundary condition')
    z0=num(d['z0'],1,500)
    objects=d['objects']
    need(isinstance(objects,list) and 1<=len(objects)<=1200,'Use 1–1200 objects')
    root=ET.Element('openEMS')
    fd=tag(root,'FDTD',NumberOfTimesteps=steps,endCriteria='1e-5',f_max=f*1e9*(1+span))
    tag(fd,'Excitation',Type=0,f0=f*1e9,fc=f*span*1e9)
    tag(fd,'BoundaryCond',**{x+y:('PEC' if d.get('boundary')=='closed' else 'PML_8') for x in 'xyz' for y in ('min','max')})
    cs=tag(root,'ContinuousStructure',CoordSystem=0)
    grid=tag(cs,'RectilinearGrid',DeltaUnit=.001,CoordSystem=0)
    props=tag(cs,'Properties')
    anchor=[set() for _ in range(3)]
    bounds=[[] for _ in range(3)]
    ports=[]; extras={}; perm=1;warnings=[]
    def add(p,align=True,r=0):
        for j,x in enumerate(p):
            bounds[j].extend([x-r,x+r])
            if align:anchor[j].add(round(x,7))
    for n,o in enumerate(objects):
        kind=o['type']
        if kind=='port':
            p,q=point(o['a']),point(o['b'])
            diff=[j for j in range(3) if p[j]!=q[j]]
            need(len(diff)==1,'A port must bridge two different points along X, Y or Z')
            j=diff[0]
            if q[j]<p[j]:p,q=q,p
            # A zero-width source requires the identical decimal as its grid line.
            p,q=([float('%.13g'%round(x,7)) for x in end] for end in (p,q))
            need(p[j]!=q[j],'Port shorter than the coordinate precision.')
            if o.get('symmetric'):
                # a is an outer return, b the center signal. Mirror a about b.
                a,b=point(o['a']),point(o['b'])
                mirror=[round(2*y-x,7) for x,y in zip(a,b)]
                add(mirror)
                extras[len(ports)+1]=(q,mirror,j) if a[j]<b[j] else (mirror,p,j)
            ports.append((p,q,j));add(p);add(q)
            continue
        er=num(o.get('er',0),0,100)
        need(er==0 or er>=1,'Use er=0 for PEC or at least 1 for material')
        sigma=num(o.get('sigma',0),0,1e9)
        if sigma:
            need(not er and (kind=='cylinder' or kind=='box' and all(x!=y for x,y in zip(o['a'],o['b'])) or kind=='polygon' and o.get('h',0)>0),'Finite conductivity requires a volume')
            warnings.append('Bulk conductivity selected. Check skin-depth resolution before estimating losses.')
        perm=max(perm,er)
        prop=tag(props,'Material' if er or sigma else 'Metal',Name='part_%d'%n)
        if sigma:tag(prop,'Property',Epsilon=1,Kappa=sigma)
        if er:tag(prop,'Property',Epsilon=er,Kappa=2*pi*f*1e9*8.8541878128e-12*er*num(o.get('loss',0),0,2))
        pr=tag(prop,'Primitives');priority=10+n
        if kind in ['box','cylinder']:
            a,b=point(o['a']),point(o['b'])
            if kind=='box':
                need(sum(x!=y for x,y in zip(a,b))>=(3 if er else 2),'Box needs positive volume. Metal may be a sheet.')
                obj=tag(pr,'Box',Priority=priority);add(a);add(b)
            else:
                r=num(o['r'],.000001);need(a!=b,'Cylinder endpoints coincide')
                obj=tag(pr,'Cylinder',Priority=priority,Radius=r);add(a,True,r);add(b,True,r)
            ends(obj,a,b)
        elif kind=='wire':
            pts=o['pts'];r=num(o['r'],.000001)
            need(not er and 2<=len(pts)<=2048,'Wire requires PEC and 2–2048 vertices')
            obj=tag(pr,'Wire',Priority=priority,WireRadius=r)
            if any(sum(abs(i-j)>1e-7 for i,j in zip(a,b))>1 for a,b in zip(pts,pts[1:])):curves.append((obj,pts))
            rectilinear=len(pts)<=24 and all(sum(abs(i-j)>1e-7 for i,j in zip(a,b))==1 for a,b in zip(pts,pts[1:]))
            for k,t in enumerate(pts):
                p=point(t);need(not k or p!=pts[k-1],f'Zero-length wire segment at vertex {k+1}');add(p,rectilinear or k in [0,len(pts)-1],r)
                tag(obj,'Vertex',X=p[0],Y=p[1],Z=p[2])
        elif kind=='polygon':
            z=num(o['z']);h=num(o.get('h',0),0);pts=o['pts']
            need(3<=len(pts)<=2048 and (not er or h>0),'Check polygon vertices or material thickness')
            k=o.get('normal',2);need(type(k)==int and k in (0,1,2),'Invalid polygon normal')
            u,v=(k+1)%3,(k+2)%3
            obj=tag(pr,'LinPoly' if h else 'Polygon',Priority=priority,Elevation=z,NormDir=k)
            if h:obj.set('Length',str(h))
            for t in pts:
                x,y=point(t,2);p=[0,0,0];p[u]=x;p[v]=y;p[k]=z;add(p,False);tag(obj,'Vertex',X1=x,X2=y)
                if len(pts)<=14:add(p)
            if d.get('layout') and d.get('expectedPEC') and len(pts)>14:
                # Resolve the gap between the central strip and the return straps
                # on the transverse mesh even when the launch is sub-wavelength.
                a= v if k==2 else u
                for pair in (pts[0],pts[-1]):
                    line=round(pair[1 if k==2 else 0],7)
                    if all(abs(line-t)>299.792458/f/res/40 for t in anchor[a]):anchor[a].add(line)
            outline.validate(pts,o.get('name','Polygon'))
            anchor[k].update([round(z,7),round(z+h,7)]);bounds[k].append(z+h)
        else:raise ValueError('Unsupported primitive')
    if geometry_only:
        need(len(ports)<len(objects),'Add geometry before creating a CAD document.')
        return
    need(0<len(ports)<=32 and len(ports)<len(objects),'Include a conductor and 1–32 lumped ports')
    active=int(num(d.get('active',1),1,len(ports)))
    need(active==d.get('active',1),'Drive port must be an integer')
    def terminal(kind,name,a,b,**kw):
        t=tag(props,kind,Name=name,**kw)
        ends(tag(tag(t,'Primitives'),'Box',Priority=9000),a,b)
    for i,(p,q,j) in enumerate(ports,1):
        branches=[(p,q,j)]
        if i in extras:branches.append(extras[i])
        for k,(a,b,axis) in enumerate(branches):
            sign=1 if k==0 else -1
            suffix=('m' if k else '')+str(i)
            terminal('LumpedElement','load'+suffix,a,b,Direction=axis,Caps=1,R=z0*len(branches))
            if i==active:terminal('Excitation','drivem' if k else 'drive',a,b,Type=0,Excite=','.join(str(-sign) if h==axis else '0' for h in range(3)))
            terminal('ProbeBox','u'+suffix,a,b,Type=0,Weight=-sign)
            mid=[(x+y)/2 for x,y in zip(a,b)]
            terminal('ProbeBox','i'+suffix,mid,mid,Type=1,Weight=sign,NormDir=axis)
    lam=299.792458/f
    pitch=lam/(res*(1+span))
    checks.check(objects,ports+list(extras.values()),pitch,warnings)
    import rfcheck
    launch=rfcheck.launch(d)
    warnings.extend(launch)
    import requirements_ai,rf_features
    tests=(d.get('designSpec') or {}).get('requirements',[])
    if tests:
        requirements_ai.validate(d,tests)
        warnings.extend(rf_features.check_line(d,requirements_ai.values(tests)))
    if extras or any('Third conductor' in w for w in launch):
        problems=[w for w in launch if any(k in w for k in ('open stub','Estimated symmetric stripline','Third conductor','too narrow for impedance','Fewer than two through ties'))]
        need(not problems,'G3 feed review required. '+' '.join(problems))

    # Thin strip edge rule. Put one third of an edge cell inside the PEC
    # instead of treating an entire additional grid line as metal.
    if extras:
        protected=[{v[k] for p,q,j in ports for v in (p,q)} for k in range(3)]
        for o in objects:
            if o['type'] not in ('box','polygon') or o.get('er'):continue
            for port in (p for p in objects if p.get('symmetric') and p['type']=='port'):
                b=port['b']
                if not checks.touches(o,b):continue
                normal=next(k for k in range(3) if port['a'][k]!=b[k])
                if o['type']=='box':
                    if o['a'][normal]!=o['b'][normal]:continue
                    pairs=[(j,sorted([o['a'][j],o['b'][j]])) for j in range(3) if j!=normal]
                    j,(lo,hi)=min(pairs,key=lambda item:item[1][1]-item[1][0])
                else:
                    if o['normal']!=normal or o.get('h'):continue
                    candidates=[]
                    for u in (0,1):
                        k=(normal+1+u)%3
                        values=[pt[1-u] for pt in o['pts'] if abs(pt[u]-b[k])<1e-6]
                        if len(values)==2:candidates.append(((normal+2-u)%3,sorted(values)))
                    if len(candidates)!=1:continue
                    j,(lo,hi)=candidates[0]
                if not lo<b[j]<hi or abs(lo+hi-2*b[j])>1e-6:continue
                n=max(1,ceil((hi-lo)*sqrt(perm)/pitch/2))
                step=(hi-lo)/(2*(n+1/3))
                for edge,side in ((lo,1),(hi,-1)):
                    if round(edge,7) in protected[j]:continue
                    xs=[round(edge+side*m*step/3,7) for m in (1,-2)]
                    if any(0<abs(x-v)<step*.25 for v in anchor[j] for x in xs):continue
                    anchor[j].discard(round(edge,7));anchor[j].update(xs)
    # Anchor the material boundaries. Apply finer spacing inside material extents.
    shape=[];minstep=1e10
    # Extra mesh lines are optional, so saved baseline XML can still be reproduced.
    adaptive=d.get('meshPolicy')=='local'
    advanced=adaptive or d.get('meshPolicy')=='focus'
    if adaptive:
        # Preserve the physical gap. Place symmetric transverse lines around the source.
        for a,b,k in ports+list(extras.values()):
            step=min(abs(a[k]-b[k])/3,pitch/2)
            for j in range(3):
                if j==k:continue
                for side in (-1,1):
                    for n in (1,2):
                        x=round(a[j]+side*step*n,7)
                        if all(abs(x-y)>max(step*.35,pitch/250) for y in anchor[j]):anchor[j].add(x)

    if advanced:
        for o in objects:
            if o['type']=='wire':
                for a,b in zip(o['pts'],o['pts'][1:]):
                    if sum(abs(x-y)>1e-7 for x,y in zip(a,b))!=1:continue
                    for axis,(x,y) in enumerate(zip(a,b)):
                        if x==y:
                            # Resolve nearby field gradients without placing vertices inside a wire.
                            r=min(2*o['r'],pitch)
                            if r>pitch/100:
                                anchor[axis].add(round(x,7))
                                for side in (-1,1):
                                    v=round(x+side*r,7)
                                    if all(abs(v-t)>.45*r for t in anchor[axis]):anchor[axis].add(v)
            elif o['type']=='cylinder':
                for axis,(x,y) in enumerate(zip(o['a'],o['b'])):
                    if x==y:
                        for side in (-1,1):
                            if adaptive:
                                v=round(x+side*o['r']/2,7)
                                if all(abs(v-t)>pitch/80 for t in anchor[axis]):anchor[axis].add(v)
                            v=round(x+side*o['r'],7)
                            if all(abs(v-t)>pitch/80 for t in anchor[axis]):anchor[axis].add(v)
            elif o['type']=='polygon' and len(o['pts'])>14:
                for local,coords in enumerate(zip(*o['pts'])):
                    axis=(o.get('normal',2)+1+local)%3
                    for v in (min(coords),max(coords)):
                        if all(abs(v-t)>pitch/80 for t in anchor[axis]):anchor[axis].add(round(v,7))
    zones=d.get('zones',[])
    need(isinstance(zones,list) and len(zones)<=12,'Use up to 12 mesh regions')
    for z in zones:
        num(z['mm'],.001,1e4)
        a,b=point(z['a']),point(z['b'])
        for j in range(3):
            need(a[j]<b[j],'Region lower corner must precede upper corner')
            for v in [a[j],b[j]]:
                if min(bounds[j])<=v<=max(bounds[j]) and all(abs(v-x)>pitch/100 for x in anchor[j]):anchor[j].add(round(v,7))
    for j in range(3):
        left,right=min(bounds[j]),max(bounds[j])
        pad=lam*.35+pitch*9
        if d.get('boundary')=='closed':pad=num(d.get('clearance',20),.1,10000)
        fixed=sorted(anchor[j]|{left-pad,right+pad})
        raw=[]
        for l,r in zip(fixed,fixed[1:]):
            fine=l>=left-1e-6 and r<=right+1e-6
            count=max(1,ceil((r-l)/pitch*(sqrt(perm) if fine else 1)))
            if curves and r>left and l<right:count=max(count,ceil((r-l)*44/lam))
            for z in zones:
                if l<z['b'][j] and r>z['a'][j]:
                    count=max(count,ceil((r-l)/z['mm']))
            if fine and j==2 and perm>1:count=max(3,count)
            need(count+len(raw)<1200,'Mesh too large. Reduce resolution or model dimensions.')
            raw.extend(l+(r-l)*k/count for k in range(count))
        raw.append(fixed[-1])
        # Smooth the transitions with bisection.
        for _ in range(10):
            lens=[b-a for a,b in zip(raw,raw[1:])]
            need(min(lens)>pitch/500,'Near-coincident mesh anchors. Align coordinates.')
            new=[]
            for k,h in enumerate(lens):
                new.append(raw[k])
                if h>2.05*min(lens[max(0,k-1):k+2]):new.append(raw[k]+h/2)
            if len(new)+1==len(raw):break
            raw=new+[raw[-1]]
        lens=[b-a for a,b in zip(raw,raw[1:])]
        minstep=min(minstep,min(lens))
        axes.append(raw)
        shape.append(len(raw));tag(grid,'XYZ'[j]+'Lines',Qty=len(raw)).text=','.join('%.13g'%x for x in raw)
    if d.get('boundary')!='closed':
        for j,g in enumerate(axes):
            need(g[8]<min(bounds[j]) and g[-9]>max(bounds[j]),'Geometry reaches absorbing layer. Increase padding.')
    for obj,pts in curves:
        obj[:]=[]
        for x,y,z in checks.trace(pts,axes):tag(obj,'Vertex',X=x,Y=y,Z=z)
    if curves:warnings.append('Diagonal wires follow a staircase of mesh edges. Check refinement.')
    if d.get('fields'):
        need(d.get('boundary')!='closed','Far field requires open space')
        low=[g[10] for g in axes];high=[g[-11] for g in axes]
        def dump(name,kind,a,b):
            t=tag(props,'DumpBox',Name=name,DumpType=kind,DumpMode=1,FileType=1)
            tag(t,'FD_Samples').text=str(f*1e9)
            ends(tag(tag(t,'Primitives'),'Box',Priority=0),a,b)
        for i in range(6):
            a=[g[11] for g in axes];b=[g[-12] for g in axes];j=i//2
            if i%2:a[j]=b[j]=high[j]
            else:b[j]=a[j]=low[j]
            for k,n in enumerate('EH'):dump(n+str(i),10+k,a,b)
        a=low.copy();b=high.copy();a[1]=b[1]=ports[active-1][0][1]
        dump('slice',10,a,b);dump('current',13,a,b)
    cells=prod(shape)
    if minstep<pitch*.1:warnings.append('Small cells may require substantially more time steps.')
    if any(o['type'] in ('wire','cylinder','polygon') for o in objects):warnings.append('Check that curved parts and gaps survive grid discretization.')
    if res<20:warnings.append('Coarse screening grid. Repeat at finer spacing.')
    if cells>5000000:warnings.append('Large grid. Check memory before running externally.')
    ET.indent(root)
    return ET.tostring(root,encoding='unicode'),dict(shape=shape,cells=cells,minstep=minstep,ports=len(ports),warnings=warnings,meshPolicy=d.get('meshPolicy','baseline'),
      portCells=[sum(min(a[k],b[k])+1e-7<x<max(a[k],b[k])-1e-7 for x in axes[k])+1 for a,b,k in ports])
def analyze(folder,d):
    folder=Path(folder);f=d['freq'];span=d['span'];z=d['z0']
    n=sum(o['type']=='port' for o in d['objects'])
    def load(name):
        samples=[]
        for line in (folder/name).read_text().splitlines():
            if line.strip() and not line.lstrip().startswith(('%','#')):
                t,v=map(float,line.split()[:2]);samples.append((t,v))
        need(len(samples)>8,'Insufficient port samples')
        return samples
    pairs=[(load('u'+str(k)),load('i'+str(k))) for k in range(1,n+1)]
    for k,port in enumerate(o for o in d['objects'] if o['type']=='port'):
        if port.get('symmetric'):
            def combine(data,other,scale):
                need(len(data)==len(other) and all(t==v for (t,_),(v,_) in zip(data,other)),'Inconsistent feed probe times')
                return [(t,(x+y)*scale) for (t,x),(_,y) in zip(data,other)]
            u,i=pairs[k]
            pairs[k]=(combine(u,load('um'+str(k+1)),.5),combine(i,load('im'+str(k+1)),1))
    freqs=[f*(1+span*(k-50)/50) for k in range(101)]
    def transform(samples,w):
        return sum(v*cmath.exp(-1j*w*t) for t,v in samples)*(samples[1][0]-samples[0][0])
    rows=[];idx=d.get('active',1)-1
    for freq in freqs:
        w=2*pi*freq*1e9
        waves=[(transform(u,w),z*transform(i,w)) for u,i in pairs]
        u,zi=waves[idx];need(abs(u+zi)>1e-28 and abs(zi)>1e-28,'No valid port drive. Inspect the gap and mesh.')
        impedance=z*u/zi
        S=[(v-i)/(u+zi) for v,i in waves]
        need(all(math.isfinite(abs(x)) for x in S+[impedance]),'Non-finite response')
        rows.append([freq,impedance.real,impedance.imag,*[[x.real,x.imag,20*math.log10(max(abs(x),1e-12))] for x in S]])
    return rows



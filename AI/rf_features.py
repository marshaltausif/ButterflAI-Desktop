"""Generic RF primitives and analytic feed checks, dimensions in mm."""
import math
from engine import need,num
import checks

def microstrip(w,h,er):
    """Thin, isolated quasi-static microstrip, Hammerstad-Jensen."""
    u=num(w,1e-6)/num(h,1e-6);num(er,1,20)
    need(.01<=u<=100,'Microstrip width/height outside the supported range.')
    a=1+math.log((u**4+(u/52)**2)/(u**4+.432))/49+math.log(1+(u/18.1)**3)/18.7
    b=.564*((er-.9)/(er+3))**.053
    ee=(er+1)/2+(er-1)/2*(1+10/u)**(-a*b)
    f=6+(2*math.pi-6)*math.exp(-(30.666/u)**.7528)
    return 376.730313668/(2*math.pi*math.sqrt(ee))*math.log(f/u+math.sqrt(1+(2/u)**2))

def width(h,er,z):
    lo,hi=.01*h,100*h
    need(microstrip(hi,h,er)<=z<=microstrip(lo,h,er),'Target impedance outside supported width range.')
    for _ in range(55):
        mid=(lo+hi)/2
        if microstrip(mid,h,er)>z:lo=mid
        else:hi=mid
    return (lo+hi)/2

def check_line(d,rules):
    mode=rules.get('feed line')
    if not mode:return []
    ports=[o for o in d['objects'] if o['type']=='port']
    need(ports,'Feed line requires a defined launch.')
    reports=[]
    for port in ports:
        if mode=='stripline':
            need(port.get('symmetric'),'Specify a symmetric feed with connected outer returns.')
            continue
        a,b=port['a'],port['b'];need(a[:2]==b[:2] and a[2]!=b[2],'Microstrip check needs a vertical feed on an XY board.')
        p,q=sorted((a,b),key=lambda pt:pt[2])
        h=q[2]-p[2]
        stock=[o for o in d['objects'] if o['type']=='box' and o.get('er') and
               abs(min(o['a'][2],o['b'][2])-p[2])<1e-6 and abs(max(o['a'][2],o['b'][2])-q[2])<1e-6 and
               all(min(x,y)<=z<=max(x,y) for x,y,z in zip(o['a'],o['b'],p))]
        need(len(stock)==1,'Need one identified dielectric across the launch.')
        sheets=[o for o in d['objects'] if o['type']=='box' and not o.get('er') and o['a'][2]==o['b'][2]]
        lines=[o for o in sheets if checks.touches(o,q)]
        grounds=[o for o in sheets if checks.touches(o,p)]
        need(len(lines)==1 and grounds,'Cannot measure the feed strip and return. Use a separate rectangular launch section.')
        o=lines[0];x,y=o['a'],o['b'];sizes=[abs(y[k]-x[k]) for k in range(2)]
        along=int(sizes[1]>sizes[0]);across=1-along;w=sizes[across]
        need(sizes[along]>w>0,'Identify an elongated rectangular feed strip.')
        stub=min(abs(q[along]-end[along]) for end in (x,y))
        need(stub<1e-6,f'Possible open stub. Port is {stub:.6g} mm inside the feed line. Move to the input end or review the launch.')
        need(abs(q[across]-(x[across]+y[across])/2)<1e-6,'Port is off the strip centerline.')
        corners=[[xx,yy,p[2]] for xx in (x[0],y[0]) for yy in (x[1],y[1])]
        need(any(all(checks.touches(g,v) for v in corners) for g in grounds),'Return does not cover the strip.')
        need(all(all(min(l,r)<=v<=max(l,r) for l,r,v in zip(stock[0]['a'],stock[0]['b'],c)) for c in corners),'Strip extends beyond its dielectric.')
        er=stock[0]['er'];z=microstrip(w,h,er);target=d['z0']
        need(abs(z/target-1)<=.1,f'Estimated line impedance {z:.2f} ohm, target {target:g} ohm. Try width {width(h,er,target):.5g} mm for this stack.')
        reports.append(f'Quasi-static microstrip estimate {z:.2f} ohm at width {w:.5g} mm. Launch at strip end.')
    return reports

def block(tool,values,prefix='rf'):
    """Expand a parameterized feature into ordinary editable construction operations."""
    args=[num(float(x)) for x in values]
    def op(s,t,v,refs=()):return dict(id=prefix+s,tool=t,args=list(map(str,v)),refs=list(refs))
    if tool=='line':
        x,y,z,length,h,er,target=args
        need(length>0 and h>0 and target>0,'Line length, substrate thickness and impedance must be positive.')
        w=width(h,er,target)
        return [op('Trace','box',[x,y-w/2,z,x+length,y+w/2,z])]
    if tool=='taper':
        x,y,z,length,w1,w2=args
        need(min(length,w1,w2)>0,'Use positive taper dimensions.')
        return [op('Taper','polygon',[2,z,0,0,0,x,y-w1/2,x+length,y-w2/2,x+length,y+w2/2,x,y+w1/2])]
    if tool=='fence':
        x,y,z,h,r,pitch,n=args
        need(n.is_integer() and 2<=n<=48 and pitch>2*r>0 and h>0,'Need 2 to 48 vias, positive depth and pitch greater than diameter.')
        return [op('Via','rod',[x,y,z,x,y,z+h,r]),op('Copies','array',[int(n)-1,pitch,0,0],[prefix+'Via'])]
    if tool=='slot':
        x,y,z,l,w,ls,ws=args
        need(l>ls>0 and w>ws>0,'Slot must be inside the plate.')
        def rect(a,b):return [x-a/2,y-b/2,z,x+a/2,y+b/2,z]
        return [op('Plate','box',rect(l,w)),op('Aperture','box',rect(ls,ws)),op('Slotted','cut',[],[prefix+'Plate',prefix+'Aperture'])]
    if tool=='transition':
        x,y,z,length,w1,w2,h,ground=args
        need(min(length,w1,w2,h)>0 and ground>w1,'Check transition widths and separation.')
        return block('taper',[x,y,z+h,length,w1,w2],prefix+'Top')+block('taper',[x,y,z,length,ground,w2],prefix+'Return')
    raise ValueError('Unknown RF feature.')


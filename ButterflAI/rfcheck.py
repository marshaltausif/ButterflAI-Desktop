"""RF checks shared by all providers, CAD and interactive runs."""
import math,re
from engine import need
import checks
# Thin strip, symmetric homogeneous dielectric (Steer, section 3.7).
cores=(.203,.305,.406,.508,.813,1.524)
def impedance(w,h,er):
 r=w/(2*h)
 need(r>0,'Positive strip width required')
 eff=r if r>=.35 else r-(.35-r)**2
 need(eff>0,'Very narrow strip outside approximation')
 return 30*math.pi/math.sqrt(er)/(eff+2*math.log(2)/math.pi)
def width(z,h,er):
 x=30*math.pi/(z*math.sqrt(er))-2*math.log(2)/math.pi
 need(x>0,'Outside the thin-strip model. Use a transmission-line solver.')
 return 2*h*(x if x>=.35 else .85-math.sqrt(.60-x))
def band(req):
 f=float(req['freq']);b=req.get('band')
 m=re.search(r'(\d*\.?\d+)\s*(ghz|mhz)?\s*(?:-|–|—|to)\s*(\d*\.?\d+)\s*(ghz|mhz)\b',req.get('prompt',''),re.I)
 if req.get('centerOnly') is True and not b:return f,.25,False
 if not b and m:
  def ghz(v,unit):return float(v)/(1000 if unit.lower()=='mhz' else 1)
  b=[ghz(m[1],m[2] or m[4]),ghz(m[3],m[4])]
 if not b:return f,.25,False
 need(isinstance(b,list) and len(b)==2,'Specify both edges in GHz.')
 l,u=map(float,b)
 need(.01<=l<u<=300,'Check lower and upper band edges in GHz.')
 span=(u-l)/(l+u)
 need(.1-1e-12<=span<=.85+1e-12,'This range cannot run in one sweep. Clear Lower and Upper to design at the center frequency, then check the band in separate simulations.')
 return (l+u)/2,span,True
def setup_blocks(d,info):
 p=d.get('layout') or {}
 if p.get('gaps')!=2 or not any(set(r.get('planes',[]))=={0,2} for r in p.get('ribbons',[])):return []
 # Only declared symmetric stripline layouts are held to this launch geometry.
 messages=[w for w in info['warnings'] if any(t in w for t in ('open stub','Estimated symmetric stripline','Third conductor detected','Fewer than two through ties','too narrow for impedance'))]
 if messages:messages.insert(0,'Repair the layered launch before solving. Place the feed at the input edge and verify both returns and the signal width.')
 return messages
def performance(rows,d):
 k=2+d['active'];a=[r[k][2] for r in rows]
 return dict(low=rows[0][0],high=rows[-1][0],worst=max(a),coverage=sum(x<=-10 for x in a)/len(a),passBand=max(a)<=-10)
def launch(d):
 """Check actual electrode edges rather than trusting the recipe label."""
 objects=d['objects'];warnings=[]
 planes=[o for o in objects if o['type']=='polygon' and not o.get('er') and not o.get('h')]
 def sheet(o,axis):
  if o['type']=='polygon' and not o.get('h') and o.get('normal',2)==axis:
   a=[v[0] for v in o['pts']];b=[v[1] for v in o['pts']]
   return [min(a),max(a),min(b),max(b)]
  if o['type']=='box' and o['a'][axis]==o['b'][axis]:
   return [v for k in (1,2) for v in sorted([o['a'][(axis+k)%3],o['b'][(axis+k)%3]])]
 for p in (o for o in objects if o['type']=='port'):
  a,b=p['a'],p['b'];axis=next(i for i in range(3) if a[i]!=b[i])
  mirror=[2*y-x for x,y in zip(a,b)]
  def at(pt):return [o for o in objects if sheet(o,axis) and checks.touches(o,pt)]
  if not (at(a) and at(b) and at(mirror)):
   if p.get('symmetric') and not all(any(checks.touches(o,t) for o in objects) for t in (a,b,mirror)):raise ValueError('Symmetric feed misses one or more electrodes.')
   continue
  if not p.get('symmetric'):warnings.append('Third conductor detected opposite the feed. Check both return paths.')
  h=math.dist(a,b)
  signal=at(b)[0];bounds=sheet(signal,axis)
  j=(axis+1)%3;k=(axis+2)%3
  er=next((o['er'] for o in objects if o.get('er') and o['type']=='box' and all(min(l,r)<=v<=max(l,r) for l,r,v in zip(o['a'],o['b'],b))),None)
  if not er:continue
  nearest=min((abs(b[u]-bounds[t]),u,t) for u,i in ((j,0),(k,2)) for t in (i,i+1))
  # Profiles propagate along X. A narrow strip side is not the rear end.
  if d.get('layout') and 0 in (j,k):
   t=0 if j==0 else 2;nearest=(abs(b[0]-bounds[t]),0,t)
  elif signal['type']=='box' and p.get('symmetric'):
   along=j if bounds[1]-bounds[0]>=bounds[3]-bounds[2] else k
   lo=0 if along==j else 2
   nearest=min((abs(b[along]-bounds[t]),along,t) for t in (lo,lo+1))
  stub,along,t=nearest
  if stub>1e-6:warnings.append(f'Interior launch. Check for an open stub ({stub:.4g} mm to the nearest edge).')
  across=k if along==j else j
  if signal['type']=='box':w=bounds[3]-bounds[2] if along==j else bounds[1]-bounds[0]
  else:
   vals=[pt[int(across==k)] for pt in signal['pts'] if abs(pt[int(along==k)]-bounds[t])<1e-6]
   if len(vals)<2:continue
   w=max(vals)-min(vals)
  if w<=.24*h: warnings.append('Strip too narrow for impedance approximation.');continue
  estimate=impedance(w,h,er)
  if abs(estimate/d['z0']-1)>.10:warnings.append(f'Estimated symmetric stripline {estimate:.1f} Ω differs from {d["z0"]:g} Ω. Check width and stack.')
  if abs(er-3.55)<.001 and min(abs(h-x) for x in cores)>.002:warnings.append('Check core availability. Nonstandard RO4003C layer thickness assumed.')
  ties=0
  for o in objects:
   if o['type'] not in ('cylinder','box') or o.get('er'):continue
   x,y=o['a'],o['b']
   if abs(min(x[axis],y[axis])-min(a[axis],mirror[axis]))>1e-6 or abs(max(x[axis],y[axis])-max(a[axis],mirror[axis]))>1e-6:continue
   pt=[(l+r)/2 for l,r in zip(x,y)]
   for z in (a[axis],mirror[axis]):
    pt[axis]=z
    need(at(pt),'Through connection misses a ground sheet. Check via placement.')
   pt[axis]=b[axis];need(not checks.touches(signal,pt),'Through connection shorts the center conductor.')
   ties+=1
  if ties<2:warnings.append('Confirm ground connections. Fewer than two through ties found at this stack.')
 return list(dict.fromkeys(warnings))


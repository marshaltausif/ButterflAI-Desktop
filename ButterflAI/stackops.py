"""Model-authored profile operations with a checked symmetric transmission line."""
import math,re
from engine import need,num
import assembly as a,layer_geometry,rfcheck
def schema():
 # A layer profile is just one optional operation, no model names or design catalog.
 n=a.number
 profile=a.record(planes=a.seq(dict(type='integer'),1,3),low=a.seq(n,2,2),high=a.seq(n,2,2),lowRate=n,highRate=n)
 return a.record(name=a.string,assumptions=a.string,length=n,width=n,layerMM=n,er=n,loss=n,lead=n,ribbons=a.seq(profile,2,12),rotations=a.seq(dict(type='integer',enum=[0,90,180,270]),1,4))
def rules():
 return """Choose construction using the required geometry. You can use general ports+bodies for any assembly OR ribbons for profiles on a three-metal symmetric stripline stack only. Do not use ribbons unless the design actually has those layers. For ribbons, choose length and width in mm, core thickness layerMM on each side, er, loss tangent, lead of straight feed, rotations about X of one or more independent panels. X runs 0 to length. Y runs -width/2 to +width/2. Plane 1 is signal between matching common returns at planes 0 and 2. Each ribbon is a sheet on one or more planes. low and high each give [initialY,finalY] for that edge. Rate per edge: positive exponential up to 12, negative for power law (minus exponent), 0 linear. First ribbon is joined ground on planes [0,2] extending both sides of y=0 at input, second ribbon signal on [1]. Signal launch width, end port and two rows of through connections are automatically solved. Do not draw those again. Do not omit any requested feature. For a balanced antipodal feed use a symmetric three-metal stack. Available RO4003C cores in mm include 0.203, 0.305, 0.406, 0.508, 0.813, 1.524. If general parts are required instead, use the following instructions."""
def stack(g,f,span,brief):
 import copy
 p=copy.deepcopy(g)
 W=num(p['width'],.1,2000);L=num(p['length'],.1,2000);h=num(p['layerMM'],.05,20);er=num(p['er'],1,30)
 num(p['loss'],0,1);lead=num(p['lead'],.05,L*.8)
 need(len(p['rotations'])==len(set(p['rotations'])) and all(k in (0,90,180,270) for k in p['rotations']),'Invalid panel orientation')
 if abs(er-3.55)<.001 and not re.search(r'\d\s*mm\s*(?:thick|layer|core|substrate)',brief,re.I):
  h=p['layerMM']=min(rfcheck.cores,key=lambda x:abs(x-h))
 z=re.search(r'(\d*\.?\d+)\s*(?:ohm|Ω)',brief,re.I)
 z0=num(float(z[1]),1,500) if z else 50
 half=rfcheck.width(z0,h,er)/2
 need(2<=len(p['ribbons'])<=12,'Check profile count.')
 ground,signal=p['ribbons'][:2]
 need(sorted(ground['planes'])==[0,2] and signal['planes']==[1],'Require two common returns and one center trace.')
 signal['low'][0]=-half;signal['high'][0]=half
 radius=min(.24*h,lead/10)
 y=min(-ground['low'][0],ground['high'][0])
 need(y>half+4*radius,'Widen the return at the launch to clear both via rows.')
 y=min(half+1.55*h,(y+half)/2)
 for r in p['ribbons']:
  need(len(set(r['planes']))==len(r['planes']) and all(type(i)==int and 0<=i<=2 for i in r['planes']),'Use valid metal plane indices.')
  for key in ('low','high'):
   for v in r[key]:num(v,-W/2,W/2)
   rate=num(r[key+'Rate'],-12,12)
   if rate<0:r[key+'Power']=-rate
  need(all(lo<hi for lo,hi in zip(r['low'],r['high'])),'Profile edges intersect.')
 p.update(gaps=2,ports=[[0,1,0]],ties=[[0,2,-y],[0,2,y]],rate=1,tune='lead',tieHalfMM=radius,pairedReturns=True,viaPitch=min(3*h,299.792458/(10*f*(1+span)*math.sqrt(er))))
 d=layer_geometry.project(p,f,22,span=span,steps=72000)
 d.update(z0=z0,name=str(p['name'])[:90],expectedPEC=2*len(p['rotations']) if len(p['ribbons'])==2 else None)
 return d,f'{p["assumptions"][:530]} Two {h:g} mm cores, {2*half:.4g} mm strip estimated at {z0:g} Ω, paired edge port and two rows of idealized square vias per panel. Panels physically separate.'


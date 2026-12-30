import math,copy,json
from constraints import check
def project(p,freq,res=20,span=.25,steps=72000):
 """Compile local frames and independent strips to primitive CAD. All geometric choices come from the recipe."""
 L,W,h,g=p['length'],p['width'],p['layerMM'],p['gaps']
 items=[]
 def rnd(x):return round(x,7)
 def z(k):return (k-g/2)*h
 spacing=max(.7,299.792458/freq*.12)
 widths=[W if a%180==0 else g*h for a in p['rotations']]
 start=-(sum(widths)+(len(widths)-1)*spacing)/2
 for m,rot in enumerate(p['rotations']):
  offset=start+widths[m]/2
  start+=widths[m]+spacing
  def transform(x,y,b):
   a,c={0:(y,b),90:(-b,y),180:(-y,-b),270:(b,-y)}[rot]
   return [rnd(x-L/2),rnd(offset+a),rnd(c)]
  def put(kind,label,**args):items.append(dict(type=kind,name='Panel '+str(m+1)+' '+label,er=0,**args))
  for i in range(g):
   put('box','layer '+str(i),a=transform(0,-W/2,z(i)),b=transform(L,W/2,z(i+1)))
   items[-1].update(er=p['er'],loss=p['loss'])
  for i,r in enumerate(p['ribbons']):
   for level in r['planes']:
    k=1 if rot%180 else 2
    def edge(pair,side):
     a,b=pair
     pts=[transform(0,a,z(level))]
     n=32
     for t in range(n+1):
      x=p['lead']+(L-p['lead'])*t/n
      rate=r.get(side+'Rate',p['rate'])
      fraction=(t/n)**r[side+'Power'] if side+'Power' in r else (math.expm1(rate*t/n)/math.expm1(rate) if rate else t/n)
      y=a+(b-a)*fraction
      pts.append(transform(x,y,z(level)))
     return pts
    coords=edge(r['low'],'low')+edge(r['high'],'high')[::-1]
    put('polygon','trace '+str(i)+' layer '+str(level),normal=k,z=coords[0][k],h=0,pts=[[v[(k+1)%3],v[(k+2)%3]] for v in coords])
  x=0
  for i,(a,b,y) in enumerate(p['ties']):
   radius=min(p.get('tieHalfMM',.12),p['lead']/4)
   n=max(1,math.ceil(p['lead']/p['viaPitch'])) if p.get('viaPitch') else 1
   if n>60 or p['lead']/n<=2*radius:raise ValueError('Check via pitch and diameter.')
   for idx in range(n):
    pos=(idx+.5)*p['lead']/n
    put('box','tie '+str(i)+' '+str(idx),a=transform(pos-radius,y-radius,z(a)),b=transform(pos+radius,y+radius,z(b)))
  for i,(a,b,y) in enumerate(p['ports']):
   put('port','feed '+str(i),a=transform(x,y,z(a)),b=transform(x,y,z(b)))
   if p.get('pairedReturns'):items[-1]['symmetric']=True
 return dict(name='AI layered assembly',freq=freq,span=span,res=res,steps=steps,z0=50,active=1,objects=items,layout=p)
def variant(recipe,factor):
 p=copy.deepcopy(recipe)
 key=p['tune']
 p[key]*=factor
 if key=='width':
  for r in p['ribbons']:
   for k in ('low','high'):r[k]=[v*factor for v in r[k]]
  for t in p['ports']+p['ties']:t[2]*=factor
 return p


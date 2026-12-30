"""Unit-aware geometry grammar with bounded scalar expressions. No code or catalog dispatch."""
from engine import need,build
import math,copy,re
import dimensions
def design(req):
 text=req['prompt']
 need(1<=len(text)<=16000,'Enter up to 16,000 characters.')
 freq=float(req['freq'])
 need(.01<=freq<=300,'Check frequency in GHz.')
 variables='freqGHz = '+str(freq)+'\nwave = 299.792458/freqGHz\n'
 lines=[]
 for i,raw in enumerate(text.splitlines(),1):
  row=raw.partition('#')[0].strip()
  if not row:continue
  if '=' in row:variables+=row+'\n'
  else:lines.append((i,row))
 parts=[]
 def shift(o,v):
  q=copy.deepcopy(o)
  add=lambda p:[round(x+y,9) for x,y in zip(p,v)]
  for k in ('a','b'):
   if k in q:q[k]=add(q[k])
  if q['type']=='wire':q['pts']=[add(p) for p in q['pts']]
  if q['type']=='polygon':
   k=q['normal'];q['z']+=v[k]
   q['pts']=[[p[j]+v[(k+j+1)%3] for j in (0,1)]for p in q['pts']]
  return q
 for i,row in lines:
  try:
   key,*args=row.replace(',',' ').split();key=key.lower()
   if key in ['sheet','extrude']:
    axis=['yz','zx','xy'].index(args.pop(0).lower())
   val=dimensions.resolve(dict(variables=variables,_cad=['='+t for t in args],_internal=True,project={}))
   n=len(val)
   group=lambda pts,k:[pts[i:i+k] for i in range(0,len(pts),k)]
   o=dict(type=key,name=key.title()+' '+str(len(parts)+1),er=0)
   if key in ('port','box','rod','substrate'):
    need(n==dict(port=6,box=6,rod=7,substrate=8)[key],'Supply two XYZ points and the required material or radius.')
    o.update(a=val[:3],b=val[3:6])
    if key=='rod':o.update(type='cylinder',r=val[6])
    if key=='substrate':o.update(type='box',er=val[6],loss=val[7])
   elif key=='wire':
    need(n>=7 and (n-1)%3==0,'Use wire radius X Y Z X Y Z …')
    o.update(r=val[0],pts=group(val[1:],3))
   elif key in ('sheet','extrude'):
    count=1 if key=='sheet' else 4
    need(n>=count+6 and (n-count)%2==0,'Use a plane, elevation and at least three pairs of coordinates.')
    o.update(type='polygon',normal=axis,z=val[0],h=0,pts=group(val[count:],2))
    if key=='extrude':o.update(h=val[1],er=val[2],loss=val[3])
   elif key=='array':
    need(n==5 and val[0].is_integer() and val[1].is_integer(),'Use array parts copies dx dy dz.')
    m,c=map(int,val[:2]);need(0<m<=len(parts) and 1<=c<=64 and len(parts)+m*c<=64,'Choose existing parts and keep total ≤64.')
    seed=parts[-m:]
    for j in range(1,c+1):
     for obj in seed:
      q=shift(obj,[x*j for x in val[2:]]);q['name']+='.'+str(j);parts.append(q)
    continue
   elif key in ('arc','helix'):
    need(n==9,'Use center X Y Z, radius, start angle, sweep angle, total rise, wire radius, segments.')
    x,y,z,r,a,da,rise,wire,num=val
    need(2<=num<=79 and num.is_integer() and r>0 and wire>0,'Choose 2–79 segments with positive radii.')
    pts=[]
    for j in range(int(num)+1):
     t=j/num;theta=math.radians(a+da*t)
     pts.append([round(v,8) for v in (x+r*math.cos(theta),y+r*math.sin(theta),z+rise*t)])
    o.update(type='wire',pts=pts,r=wire)
   else:raise ValueError('Unknown tool '+key)
   parts.append(o);need(len(parts)<=64,'64-part limit for native CAD.')
  except Exception as exc:raise ValueError(f'Line {i} · {exc}') from None
 d=dict(name='Parametric assembly',objects=parts,blueprint=text,freq=freq,span=.25,res=22,steps=32000,active=1,z0=50)
 has=any(o['type']=='port' for o in parts)
 if has:_,info=build(d)
 else:
  build(d,geometry_only=True)
  info=dict(cells=0,warnings=['Add a port before simulation.'])
 return dict(project=d,warnings=info['warnings'],grid=info['cells'],assumptions='Built on this computer from your dimensions. Coordinates in mm. No model called.')


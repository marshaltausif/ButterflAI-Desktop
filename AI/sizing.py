"""Extract independent CAD dimensions from any assembly, preserving shared faces."""
import math,re,copy
from engine import build,need
from dimensions import resolve

def coords(o):
 t=o['type']
 if t=='polygon':
  k=o['normal']
  for v in o['pts']:
   for i,x in enumerate(v):yield (k+1+i)%3,x
  yield k,o['z']
  yield k,o['z']+o.get('h',0)
 elif t=='wire':
  for p in o['pts']:yield from enumerate(p)
 else:
  for p in (o['a'],o['b']):yield from enumerate(p)
def link(project,brief):
 d=copy.deepcopy(project)
 # Ports, board boundaries, and all explicitly specified lengths are fixed in auto mode.
 other=re.sub(r'\d*\.?\d+\s*mm\s+(?:(?:central|centered|feed|port)\s+)*gap\b','',brief.lower())
 fixed=bool(re.search(r'\d\s*(?:mm|cm|metres?|meters?|m\b|µm|um\b|inches?|inch\b|mil\b|")|do not (?:change|resize)|exact (?:coordinates|dimensions)',other))
 pins=[set() for _ in range(3)]
 metal=[set() for _ in range(3)]
 ext=[set() for _ in range(3)]
 for o in d['objects']:
  for k,v in coords(o):
   (pins if o['type']=='port' or o.get('er') else metal)[k].add(v)
   if o.get('er'):ext[k].add(v)
  if o.get('symmetric'):
   for k,(a,b) in enumerate(zip(o['a'],o['b'])):pins[k].add(2*b-a)
 variables={};maps=[{} for _ in range(3)];tunable=[]
 for k in range(3):
  if not pins[k]:continue
  # A monotone piecewise linear map preserves coordinate ordering and coincidences.
  # Independent outer spans grow away from the nearest fixed plane.
  for sign in (-1,1):
   start=max(sign*x for x in pins[k])
   side=sorted(x for x in metal[k] if sign*x>start+1e-6)
   if not side:continue
   span=max(sign*x for x in side)-start
   key='XYZ'[k]+('minus' if sign<0 else 'plus')+'Reach'
   variables[key]=span
   for x in side:maps[k][x]=f'{sign*start!r}+({(x-sign*start)/span!r})*{key}'
   if span>0.004*299.792458/d['freq']:tunable.append(key)
  # Interior dimensions move between fixed planes, never move the feed or stock.
  ordered=sorted(pins[k])
  for a,b in zip(ordered,ordered[1:]):
   side=sorted(x for x in metal[k] if a+1e-6<x<b-1e-6)
   if not side or len(variables)>=42:continue
   mid=min(side,key=lambda x:abs((a+b)*.5-x))
   key='XYZ'[k]+'Offset'+str(len(variables)+1)
   variables[key]=mid-a
   for x in side:
    if x<=mid:maps[k][x]=f'{a!r}+{(x-a)/(mid-a)!r}*{key}'
    else:maps[k][x]=f'{b!r}-{(b-x)/(b-mid)!r}*({b-a!r}-{key})'
   if mid-a<(b-a)*.85 and mid-a>.004*299.792458/d['freq']:tunable.append(key)
 def val(k,x):return maps[k].get(x,x)
 def vec(p):return [val(k,v) for k,v in enumerate(p)]
 for i,o in enumerate(d['objects']):
  if o['type']=='port' or o.get('er'):continue
  f={}
  if o['type']=='polygon':
   k=o['normal']
   f['pts']=[[val((k+1+i)%3,x) for i,x in enumerate(p)] for p in o['pts']]
   f['z']=val(k,o['z'])
   if o['h']>0:
    end=val(k,o['z']+o['h'])
    f['h']=f"({end})-({f['z']})"
  elif o['type']=='wire':f['pts']=[vec(p) for p in o['pts']]
  else:f.update(a=vec(o['a']),b=vec(o['b']))
  if 'r' in o and len(variables)<60:
   key='Radius'+str(i+1);variables[key]=o['r'];f['r']=key
  if any(str(expr)!=str(o[field]) for field,expr in f.items()):o['formulas']=f
 if not variables:return project,[], 'No free conductor dimensions.'
 text='\n'.join(k+' = '+repr(v) for k,v in variables.items())
 d=resolve(dict(project=d,variables=text,selected=0,formulas=d['objects'][0].get('formulas',{})))['project']
 tunable.sort(key=variables.get,reverse=True)
 reason='Explicit dimensions supplied. Automatic resizing paused.' if fixed else '' if tunable else 'No free spans outside fixed faces.'
 return d,([] if fixed else tunable),reason

def candidate(req):
 d=req['project'];factors=req['factors'];need(isinstance(factors,dict) and 1<=len(factors)<=48,'Choose dimensions.')
 lines=[];used=set()
 for line in d['variables'].splitlines():
  k,_,v=line.partition('=');k=k.strip()
  if k in factors:
   factor=factors[k]
   need(type(factor) in (int,float) and .8<=factor<=1.2,'Sizing outside bounds.')
   used.add(k);line=k+' = '+repr(float(v)*factor)
  lines.append(line)
 need(used==set(factors),'Missing named dimension.')
 out=resolve(dict(project=d,selected=0,variables='\n'.join(lines),formulas=d['objects'][0].get('formulas',{})))['project']
 for before,after in zip(d['objects'],out['objects']):
  if before['type']=='port' or before.get('er'):need(before==after,'Changing stock or feeds is prohibited.')
 need(d['objects']!=out['objects'],'No change in geometry.')
 build(out)
 return out


def profile(d,brief):
 # Warp the interior of every edge independently. Keep terminal and aperture vertices, stock, and vias fixed.
 keys=[];p=d['layout']
 for o in d['objects']:
  if o['type']!='polygon':continue
  k=1 if o['normal']==2 else 0
  index=int(o['name'].split('trace ')[1].split()[0])+1
  coords=copy.deepcopy(o['pts'])
  for half,side in ((coords[:34],'Low'),(coords[34:][::-1],'High')):
   start,end=half[0][k],half[-1][k]
   if abs(end-start)<1e-6:continue
   key=f'Trace{index}{side}Slope'
   if key not in keys:keys.append(key)
   for pt in half[2:-1]:
    t=(pt[k]-start)/(end-start)
    pt[k]=f'{pt[k]!r}+({(end-start)*t*(1-t)!r})*({key}-1)'
  o['formulas']=dict(pts=coords)
 text='\n'.join(k+' = 1' for k in keys)
 linked=resolve(dict(project=d,variables=text,selected=0,formulas=d['objects'][0].get('formulas',{})))['project']
 locked=bool(re.search('fixed (?:slope|profile)|do not (?:resize|change)',brief,re.I))
 return linked,[] if locked else keys,'Profiles locked by brief.' if locked else ''

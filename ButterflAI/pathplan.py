"""Structured local path planning in wavelength coordinates."""
import json,re,math
from engine import need
def plan(s,f,m,send):
 if not re.search(r'zig[ -]?zag|meander|bent wire|wire radiator',s,re.I) or not re.search(r'ground',s,re.I) or re.search(r'printed|untrusted|mm|dielectric|dual|array|substrate|stack|reference data',s,re.I):return
 if re.search(r'zig[ -]?zag',s,re.I):
  if re.search(r'angle|degrees?|turns?|segments?|horizontal|pitch|spacing|length|width|height|radius|polariz|dipole|loop|coax|radial',s,re.I):return
  props=dict(segments=dict(type='integer',enum=list(range(4,13))),tiltFromVertical=dict(type='integer',enum=[25,30,35,40,45,50,55,60]))
  schema=dict(type='object',properties=props,required=list(props),additionalProperties=False)
  msg='Choose segment count and inclination from vertical for a compact, symmetric zigzag wire above ground. Prefer 5-7 segments and moderate tilt.'
  res=send('http://127.0.0.1:11434/api/chat',dict(model=m,think=False,stream=False,format=schema,messages=[dict(role='system',content=msg),dict(role='user',content=s)],options=dict(num_ctx=2048,num_predict=90,temperature=0)),timeout=100)
  d=json.loads(res['message']['content'])
  need(all(d[k] in v['enum'] for k,v in props.items()),'Invalid bend parameters.')
  n=int(d['segments'])
  pts=[[i%2*math.tan(math.radians(d['tiltFromVertical'])),0,i] for i in range(n+1)]
 else:
  point=dict(type='array',items=dict(type='number'),minItems=3,maxItems=3)
  schema=dict(type='object',properties=dict(path=dict(type='array',items=point,minItems=4,maxItems=18)),required=['path'],additionalProperties=False)
  msg='Plan a continuous antenna wire above a grounded horizontal plane. Coordinates are relative units. Start at [0,0,0]. Return ordered XYZ vertices tracing the requested shape. Z increases upward. For zigzags alternate X positive then negative. No duplicate points. The compiler handles ground, scaling and port.'
  res=send('http://127.0.0.1:11434/api/chat',dict(model=m,think=False,stream=False,format=schema,messages=[dict(role='system',content=msg),dict(role='user',content=s)],options=dict(num_ctx=2048,num_predict=420,temperature=0)),timeout=115)
  pts=json.loads(res['message']['content'])['path']
 need(len(pts)>=4 and all(len(p)==3 and all(math.isfinite(x) for x in p) for p in pts),'Invalid wire path.')
 pts=[p for j,p in enumerate(pts) if j==0 or p!=pts[j-1]]
 need(len(pts)>=4,'No continuous path.')
 if re.search(r'zig[ -]?zag',s,re.I):
  deltas=[b[0]-a[0] for a,b in zip(pts,pts[1:])]
  need(sum(a*b<0 for a,b in zip(deltas,deltas[1:]))>=2,'Require at least two changes of X direction.')
 L=299.792458/f
 scale=.245*L/sum(math.dist(a,b) for a,b in zip(pts,pts[1:]))
 points=[[round((v-o)*scale+(L*.016 if j==2 else 0),6) for j,(v,o) in enumerate(zip(p,pts[0]))] for p in pts]
 need(min(p[2] for p in points)>L*.004,'The wire intersects ground.')
 a=.26*L
 return dict(name='Formed wire / '+str(f)+' GHz',assumptions='Ollama path normalized to 0.245 free-space wavelengths. PEC ground, thin wire and a 50 Ω vertical gap. Review the path and refine the mesh.',geometry=dict(parts=[dict(name='Ground',type='box',a=[-a,-a,0],b=[a,a,0]),dict(name='Path',type='wire',pts=points,r=L*.002),dict(name='Feed',type='port',a=[0,0,0],b=points[0])]))

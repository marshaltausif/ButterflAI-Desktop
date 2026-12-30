"""Dimensioned RF components. Compiler uses SI-derived mm and idealized feeds."""
import math,re
from engine import need

def options(s):
 if re.search(r'array|stack|coupled|fractal|dual|reflector|slot|crossed|coax|parasitic|multiband|loaded|multiple|balun|ohms?|corrugat|cm\b|inch',s):return None,None
 if re.search(r'\bhorn\b',s) and not re.search('conical|circular|ridg|lens|sector|multimode|smooth|e-plane|h-plane|waveguide port|mm|wr[ -]*[0-9]',s):
  return 'horn',dict(guideWidth=[.71,.74,.77,.8],guideHeight=[.32,.35,.38,.4],apertureWidth=[1.7,1.9,2.1,2.3],apertureHeight=[1.2,1.4,1.6],flareLength=[1.3,1.6,1.8,2],probeLength=[.16,.18,.2,.22])
 if re.search(r'\b(?:helical|helix)\b',s) and not re.search('quadrifilar|normal.mode|conical|taper|bifilar|printed|mm|diameter|pitch|spacing',s):
  return 'helix',dict(circumference=[.92,.96,1,1.04],pitch=[.19,.21,.23,.25],turns=[3,4,5,6,7,8],groundWidth=[.95,1.1,1.25,1.4])
 if re.search(r'\bpatch\b',s) and not re.search('inset|circular|triangle|triangular|notch|elliptic|proximity|line.fed|edge.fed|ring|printed feed|shorting|u.shape|e.shape|mm|width|length|polariz|square|feed line',s):
  if re.search('rogers|rt.?duroid',s) and not re.search('4003|5880|4350',s):return None,None
  return 'plate',dict(widthFactor=[.96,.98,1,1.02,1.04],lengthFactor=[.985,1,1.015],feedFraction=[.13,.15,.17,.19,.21],margin=[.08,.1,.12,.14])
 if re.search(r'\b(?:inverted[ -]?l|l[ -]shaped monopole)\b',s) and 'mm' not in s:
  return 'crooked',dict(totalLength=[.225,.23,.24,.25],heightFraction=[.32,.4,.5,.6,.67],groundWidth=[.6,.7,.8,.9])
 if re.search(r'\b(?:monopole|quarter[ -]wave vertical)\b',s) and not re.search('mm|radial|bent|folded|loaded|printed|wire length|sleeve|plate|spiral|zig|meander|loop|patch|slot|groundless|disk|discone|cone|disk|inverted|planar|taper|pifa|pcb|fr.?4|rogers',s):
  return 'rod',dict(totalLength=[.225,.23,.24,.25],groundWidth=[.6,.7,.8,.9])
 return None,None

def compile(kind,c,s,f):
 L=299.792458/f
 parts=[]
 def box(name,a,b,er=0,loss=0):parts.append(dict(name=name,type='box',a=a,b=b,er=er,loss=loss))
 def wire(name,pts,r):parts.append(dict(name=name,type='wire',pts=pts,r=r))
 def feed(a,b):parts.append(dict(name='Feed',type='port',a=a,b=b))
 if kind=='horn':
  a,b=c['guideWidth']*L/2,c['guideHeight']*L/2
  n=10
  dx=(L*c['apertureWidth']/2-a)/n;dy=(L*c['apertureHeight']/2-b)/n
  guide=.68*L
  box('Backshort',[-a-dx,-b-dy,-guide],[a+dx,b+dy,-guide])
  for i in range(n+1):
   x=a+i*dx;y=b+i*dy
   u=(i-1)*L*c['flareLength']/n if i else -guide
   v=i*L*c['flareLength']/n
   # Two cell lips overlap the following section by one grid interval.
   X=x+2*dx;Y=y+2*dy
   for j,(p,q) in enumerate([([-X,-Y,u],[-x,Y,v]),([x,-Y,u],[X,Y,v]),([-x,-Y,u],[x,-y,v]),([-x,y,u],[x,Y,v])]):
    box('Section %02d wall %d'%(i,j+1),p,q)
  t=-guide+L/(4*math.sqrt(1-(L/(4*a))**2))
  g=.038*L
  wire('Probe',[[0,-b+g,t],[0,-b+c['probeLength']*L,t]],.009*L)
  feed([0,-b,t],[0,-b+g,t])
  name='Pyramidal horn'
  note=f'Stepped PEC approximation, +Z radiation axis. {2*a:.2f} × {2*b:.2f} mm waveguide. Ideal probe and backshort, not a calibrated waveguide port. Confirm aperture, match and gain.'
 elif kind=='plate':
  er,loss,mat=(3.55,.0027,'RO4003C') if '4003' in s else (2.2,.0009,'RT5880') if '5880' in s else (3.66,.0037,'RO4350B') if '4350' in s else (4.3,.02,'FR4')
  h=round(min(1.6,.016*L),7)
  w=L/2*math.sqrt(2/(er+1))*c['widthFactor']
  eff=(er+1)/2+(er-1)/2/math.sqrt(1+12*h/w)
  fringe=.412*h*(eff+.3)*(w/h+.264)/((eff-.258)*(w/h+.8))
  l=(L/(2*math.sqrt(eff))-2*fringe)*c['lengthFactor']
  x=l/2+c['margin']*L;y=w/2+c['margin']*L
  box(mat,[-x,-y,0],[x,y,h],er,loss);box('Ground',[-x,-y,0],[x,y,0]);box('Patch',[-l/2,-w/2,h],[l/2,w/2,h])
  feed([-l*c['feedFraction'],0,0],[-l*c['feedFraction'],0,h])
  name='Rectangular patch'
  note=f'{mat} estimate, εr {er}, thickness {h:.3g} mm. Fringing-corrected rectangular PEC patch and ideal vertical feed. Confirm laminate values.'
 else:
  a=L*c['groundWidth']/2;g=L*.026
  box('Ground',[-a,-a,0],[a,a,0])
  if kind=='helix':
   m=re.search(r'(\d+)\s*[- ]?turn',s)
   turns=int(m[1]) if m else next((i for i,t in enumerate('zero one two three four five six seven eight nine ten'.split()) if t+' turn' in s.replace('-',' ')),int(c['turns']))
   need(1<=turns<=12,'Use 1 to 12 whole turns in the wire editor.')
   radius=c['circumference']*L/math.tau;direction=-1 if re.search('left|lhcp',s) else 1
   pts=[[round(radius*math.cos(math.tau*j/32),7),round(direction*radius*math.sin(math.tau*j/32),7),round(g+j*c['pitch']*L/32,7)] for j in range(turns*32+1)]
   name=str(turns)+'-turn helix';note='Axial-mode winding over a PEC plane. Staircased wire path. Inspect the terminal, polarization and mesh convergence.'
  else:
   length=L*c['totalLength']
   pts=[[0,0,g],[0,0,g+length]];name='Vertical monopole'
   if kind=='crooked':
    z=c['heightFraction']*length
    pts=[[0,0,g],[0,0,g+z],[length-z,0,g+z]];name='Inverted L'
   note='Quarter-wave estimate on a finite square PEC ground.'
  wire('Radiator',pts,.005*L);feed([*pts[0][:2],0],pts[0])
 return dict(name=f'{name} / {f:g} GHz',geometry=dict(parts=parts),assumptions=note+' Ideal 50 Ω source. Initial dimensions require tuning.')


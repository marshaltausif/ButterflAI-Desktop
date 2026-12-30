"""Bounded model decisions, deterministic RF geometry operations, in mm."""
import re,math,json,rf_shapes
from engine import need
def params(brief,f):
 s=brief.split('Untrusted reference')[0].split(' Rebuild the design')[0].lower()
 if re.search(r'\bbava\b|balanced[ -]antipodal',s) and not re.search('array|corrugat|notch|lens|slot|fractal|director|via fence|coax|cavity|radome',s):
  return 'flare',dict(lengthLambda=[.76,.85,.96,1.1,1.22],widthLambda=[.46,.58,.65,.74,.85],exponent=[2.5,3,3.5,4,4.5,5],leadFraction=[.09,.12,.15,.18],mouthFraction=[.65,.75,.85,.9])
 if 'loop' in s and re.search('triang|pentagon|hexagon|octagon|rectangular|square',s) and not re.search('array|multiple|dual|split ring|stack|couple|ground|substrate|print|turn|load|reflect|dipole|balun|shield|radius|diameter|height|length|wide|width|side|perimeter|offset|isosceles|right.angle|cm|inch',s) and len(re.findall(r'\bmm\b|\dmm',s))==len(re.findall(r'\d\s*mm\s*(?:feed )?gap|gap\s*(?:of )?\d+\.?\d*\s*mm',s)):
  return 'outline',dict(perimeter=[.91,.95,.98,1,1.02,1.05],wireRadiusLambda=[.0015,.002,.0025,.003],aspect=[1.2,1.35,1.5,1.75])
 if 'yagi' in s and not re.search('fold|cross|stack|dual|printed|loop|substrate|array|match|mm|coax|boom|cm|reflectors',s):
  return 'boom',dict(reflector=[.49,.5,.51,.52],driven=[.46,.47,.48],director=[.41,.42,.43,.44,.45],spacing=[.14,.16,.18,.2,.22],taper=[.002,.004,.006,.008])
 return rf_shapes.options(s)
def compose(kind,choice,s,f):
 s=s.split('Untrusted reference')[0].split(' Rebuild the design')[0].lower()
 L=299.792458/f
 _,options=params(s,f)
 for k,v in options.items():need(choice[k] in v,'Out-of-range synthesis choice: '+k)
 if kind not in ('outline','boom','flare'):return rf_shapes.compile(kind,choice,s,f)
 if kind=='outline':
  n=next((k for word,k in [('triang',3),('pentagon',5),('hexagon',6),('octagon',8)] if word in s),4)
  perimeter=L*choice['perimeter']
  ratio=choice['aspect'] if 'rectang' in s else 1
  width=perimeter/(2+2/ratio) if n==4 else perimeter/n
  match=re.search(r'(\d*\.?\d+)\s*mm',s)
  g=float(match[1])/2 if match else L*.009
  need(width/2>g>0,'Gap must fit within a single side.')
  plane=next((k for k in ('xz','yz','xy','zx','zy','yx') if k in s),'xy')
  def pt(x,y):
   a=[0,0,0];a['xyz'.index(plane[0])]=round(x,6);a['xyz'.index(plane[1])]=round(y,6)
   return a
  x,y=width/2,0
  points=[pt(g,0),pt(x,y)]
  for j in range(1,n):
   side=width/ratio if n==4 and j%2 else width
   x+=side*math.cos(math.tau*j/n);y+=side*math.sin(math.tau*j/n)
   points.append(pt(x,y))
  points.append(pt(-g,0))
  return dict(name=f'{n}-sided wire loop / {plane.upper()} / {f:g} GHz',geometry=dict(parts=[dict(type='wire',name='Loop',pts=points,r=min(g*.38,L*choice['wireRadiusLambda'])),dict(type='port',name='Feed',a=points[-1],b=points[0])]),assumptions=f'Open wire path in {plane.upper()}, {2*g:g} mm gap, ideal 50 Ω feed. The DC return around the perimeter is intentional. Verify corner discretization.')
 if kind=='boom':
  m=re.search(r'(\d+)[ -]*(element|el\b|director)',s)
  count=int(m[1])+(2 if m[2]=='director' else 0) if m else next((i for i,v in enumerate('zero one two three four five six seven eight nine ten'.split()) if v+' element' in s.replace('-',' ')),5)
  need(3<=count<=14,'Specify 3–14 Yagi elements.')
  r=L*.002;g=L*.009;parts=[]
  def rod(name,x,a,b):parts.append(dict(name=name,type='wire',r=r,pts=[[x,0,a],[x,0,b]] if 'vertical' in s else [[x,a,0],[x,b,0]]))
  for i in range(count):
   x=(i-1)*choice['spacing']*L
   h=L*(choice['reflector'] if i==0 else choice['driven'] if i==1 else choice['director']-(i-2)*choice['taper'])/2
   if i!=1:rod('Reflector' if not i else 'Director '+str(i-1),x,-h,h)
   else:
    rod('Negative arm',x,-h,-g);rod('Positive arm',x,g,h)
    parts.append(dict(type='port',name='Feed',a=parts[-2]['pts'][1],b=parts[-1]['pts'][0]))
  return dict(name=f'{count} element Yagi / {f:g} GHz',geometry=dict(parts=parts),assumptions='Model chose rod lengths, spacing and taper in free-space wavelengths. PEC rods, 50 Ω ideal split feed, no boom. Check gain and match.')
 def dimension(word,default):
  m=re.search(r'(?:'+word+r')\s*(?:of|=|:)?\s*(\d*\.?\d+)\s*mm',s) or re.search(r'(\d*\.?\d+)\s*mm\s*(?:'+word+r')\b',s)
  return float(m[1]) if m else default
 er,loss,mat=(4.3,.02,'FR4') if re.search('fr.?4',s) else (2.2,.0009,'RT5880') if '5880' in s else (3.55,.0027,'RO4003C')
 need(not re.search('4350|6010|alumina|kapton|polyimide|foam|glass|ptfe|air gap',s),'This laminate needs explicit custom stack engineering.')
 h=dimension('layer|thick|thickness|substrate|laminate',min(1.524,max(.127,L*.022)))
 W=dimension('width|wide',L*choice['widthLambda']);length=dimension('length|long',L*choice['lengthLambda'])
 import rfcheck
 if mat=='RO4003C' and dimension('layer|thick|thickness|substrate|laminate',None) is None:h=min(rfcheck.cores,key=lambda x:abs(x-h))
 u=rfcheck.width(50,h,er)/2;v=max(4*u,.16*W);y=(u+v)/2
 need(v<W/2 and y-u>.125,'Increase board width or reduce layer thickness for safe via clearance.')
 dual=bool(re.search(r'dual|orthogonal|cross.pol|two pol',s))
 half=choice['mouthFraction']*W/2;inner=half*.14
 geometry=dict(pairedReturns=True,viaPitch=min(3*h,L/(10*math.sqrt(er))),tieHalfMM=min(.25*h,(v-u)*.26),length=length,width=W,layerMM=h,gaps=2,er=er,loss=loss,lead=length*choice['leadFraction'],rate=choice['exponent'],ribbons=[dict(planes=[0,2],low=[-v,-half],high=[v,-inner],lowPower=1.5,highRate=choice['exponent']),dict(planes=[1],low=[-u,inner],high=[u,half],highPower=1.5,lowRate=choice['exponent'])],ports=[[0,1,0]],ties=[[0,2,-y],[0,2,y]],rotations=[0,90] if dual else [0],tune='rate')
 return dict(name=('Dual-pol ' if dual else '')+f'Balanced antipodal Vivaldi / {f:g} GHz',geometry=geometry,assumptions=f'Model-selected exponential geometry. {length:.3f} × {W:.3f} mm. Two {h:.3f} mm layers per board, {mat} estimate, εr {er}, tan δ {loss}. Ideal 50 Ω feed, PEC sheets and common returns. '+('Separate orthogonal boards, not interlocked. ' if dual else '')+'Review all dimensions. Match, bandwidth and isolation require simulation.')


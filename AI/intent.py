"""Compile explicit construction constraints before inferring unspecified dimensions."""
import re,math,json
from engine import need,num
import assembly as a

def spec(brief):
 s=brief.lower().replace('−','-')
 paths={}
 for m in re.finditer(r'\b(negative|positive|minus|plus)\s+(?:terminal|arm|side|end)\b([^.;\n]*)',s):
  route=re.findall(r'([+-])\s*([xyz])\b',m[2])
  if route:paths['-' if m[1] in ('negative','minus') else '+']=route
 axis=re.search(r'(?:feed|port|gap)\s+(?:gap\s+)?(?:along|on|parallel to)\s+(?:the\s+)?([xyz])\b',s)
 gap=re.search(r'(\d*\.?\d+)\s*mm\s+(?:feed\s+)?gap\b',s)
 if not (len(paths)==2 and axis and re.search(r'(?:wire|trace|polyline)',s) and not re.search(r'ground|reflector|substrate|plate|parasitic|director|board|capacitor|resistor|load|coax|array|multiple|dielectric|layer|offset|(?:three|four|[2-9])\s+port',s)):return None
 if sum(map(len,paths.values()))>48:return None
 return paths,axis[1].upper(),float(gap[1]) if gap else None

def prepare(brief,freq):
 spec0=spec(brief)
 if not spec0:
  # A specified CAD operation list narrows only the legal primitives and their data types.
  # The model still decides all corners, dimensions, attachments, and placements.
  stock=brief.lower()
  matches=re.findall(r'\b([1-9]|one|two|three|four|five|six|seven|eight|nine)\s+(?:(?:flat|metal|pec|rectangular|solid|conducting|thin)\s+)*(boxes|box|rods?|cylinders?)\b',stock)
  axis=re.search(r'(?:feed|port|gap)\s+(?:gap\s+)?(?:along|on|parallel to)\s+(?:the\s+)?([xyz])\b',stock)
  gap=re.search(r'(\d*\.?\d+)\s*mm\s+(?:feed\s+)?gap\b',stock)
  if matches and gap and axis and re.search('no other objects|nothing else|only these',stock) and 'origin' in stock and not re.search('ground plane|wire|sheet|substrate|dielectric|via|parasitic|array|ports|feeds|polari',stock):
   ops=[]
   for n,k in matches:
    count=int(n) if n.isdigit() else 'zero one two three four five six seven eight nine'.split().index(n)
    ops+=['box' if k.startswith('box') else 'rod']*count
   if 1<=len(ops)<=16:
    k='xyz'.index(axis[1]);h=float(gap[1])/2
    fields={}
    plane=re.search(r'\b(xy|yz|zx|xz|zy|yx)\b',stock)
    # Flange faces with a known plane and axis: lengths and widths are independent unknowns.
    anchored=plane and axis[1] in plane[1] and ops==['box','box'] and ('flat' in stock or 'planar' in stock)
    for i,t in enumerate(ops,1):
     fields[t+str(i)]=a.record(length=a.number,width=a.number) if anchored else a.record(start=a.xyz,end=a.xyz,**({'radius':a.number} if t=='rod' else {}))
    text=f'Choose opposite corner coordinates for each PEC box or endpoints and radius for rods. Units mm, free space wavelength {299.792458/freq:g} mm. An ideal port already spans from {-h:g} to {h:g} on {axis[1].upper()} with other coordinates zero. Ensure contact on both sides without shorting. Return only JSON.'
    unequal=bool(re.search('different widths?|unequal widths?|widths? (?:must )?differ',stock))
    if anchored and unequal:
     fields['box2']=a.record(length=a.number,widthFactor=dict(type='number',enum=[.6,.75,.8,1.2,1.35,1.5]))
    if anchored:text=f'Choose individual positive length along {axis[1]} and transverse width for each planar conductor extending out from a feed. Only mm. Free space wavelength {299.792458/freq:g} mm. Respect all constraints. JSON only.'
    if unequal and anchored:text+=' For box2 choose widthFactor, a multiplier of box1 width. Widths must differ.'
    def decode_boxes(data):
     bodies=[]
     for index,t in enumerate(ops,1):
      rec=data[t+str(index)]
      if anchored:
       if unequal and index==2:rec=dict(rec,width=data['box1']['width']*rec['widthFactor'])
       cross='xyz'.index(plane[1].replace(axis[1],''))
       direction=(-1 if index==1 else 1)
       a0=[0.,0.,0.];a1=a0.copy()
       a0[k]=direction*h;a1[k]=direction*(h+num(rec['length'],.001))
       a0[cross]=-num(rec['width'],.001)/2;a1[cross]=-a0[cross]
       rec={'start':a0,'end':a1}
      bodies.append(dict(shape=t,points=[rec['start'],rec['end']],anchor='world',size=rec.get('radius',0),er=0,loss=0))
     return dict(name=brief[:72],assumptions='Specified primitive count and port. Model-suggested body coordinates.',ports=[dict(axis=axis[1].upper(),center=[0,0,0],gap=2*h,dcReturn=False)],bodies=bodies)
    return text,a.record(**fields),decode_boxes,'Constrained primitives'
  import stackops
  # Supply just the geometry dialect needed by the requested physical construction.
  if re.search(r'\bbava\b|balanced[ -]antipodal|three[ -]metal|(?:tapered|flared).*stripline|stripline.*(?:flare|taper)',stock) and not re.search(r'\b(?:cutout|slots?|notch|lens|corrugat\w*|reflector|vias? in signal|array)\b',stock):
   return stackops.rules()+' Choose the profile operation. Keep 0 < lead < 0.8 * length.',stackops.schema(),lambda x:x,'Layer profiles'
  return a.instructions(freq),a.schema(),lambda x:x,'Freeform CAD' 
 paths,axis,gap=spec0
 keys=[('neg' if side=='-' else 'pos')+str(i+1) for side in ('-','+') for i in range(len(paths[side]))]
 fields={k:a.number for k in keys}
 if not gap:fields['gap']=a.number
 fields['radius']=dict(type='number',enum=[round((gap or 299.792458/freq*.01)*x,6) for x in (.08,.12,.16,.2,.25,.3)])
 prompt=f'Choose each requested wire segment length in mm. Free-space wavelength {299.792458/freq:.3f} mm. Use positive lengths, ordered outward from each terminal. neg1 means first negative-side segment, pos1 first positive-side segment. Match requested total length, gap and radius in mm. Select a thin wire radius from the allowed values. Return only JSON. No coordinates.'
 def decode(data):
  need(set(data)==set(fields),'All named dimensions are required.')
  g=gap or num(data['gap'],.001);r=num(data['radius'],.00001)
  body=[];total=sum(num(data[k],.001) for k in keys)
  # Relative segment weights are normalized only when the brief explicitly asks for this length.
  normalize=bool(re.search('half[- ]wave|half a wavelength',brief,re.I)) and not re.search(r'\d\s*mm(?!\s+(?:feed )?gap)',brief,re.I)
  ratio=(149.896229/freq)/total if normalize else 1
  for side in ('-','+'):
   pts=[]
   for idx,(sign,k) in enumerate(paths[side]):
    length=data[('neg' if side=='-' else 'pos')+str(idx+1)]*ratio
    pt=[0.,0.,0.];pt['xyz'.index(k)]=round(length*(1 if sign=='+' else -1),6);pts.append(pt)
   body.append(dict(shape='trace',anchor='1'+side,points=pts,size=r,er=0,loss=0))
  return dict(name=brief[:72],assumptions='Explicit paths and shared port anchors. Model supplied segment dimensions.'+(' Normalized to the requested half wavelength.' if normalize else ''),ports=[dict(axis=axis,center=[0,0,0],gap=g,dcReturn=False)],bodies=body)
 return prompt,a.record(**fields),decode,'Dimensioned paths'


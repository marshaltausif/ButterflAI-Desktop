"""Use a small structured vocabulary for simple conductors. No model code is executed."""
import re,math,json
from engine import need
def family(s):
 if re.search(r'zig|tilt|(?:xz|yz|zx|zy)\b|slop|feed[s]|diameter|inclined|ohm|turns?|patch|rectangular ground|flare angle|degrees?|offset|asymmetr|square ground plane with|coupled|multiple|phased|array|yagi|folded|cross|dual|polariz|stack|parasitic|slot|bent|loaded|sleeve|spiral|taper|balun|substrate|fr.?4|rogers|helic|trapez|log.period|multi|coax|inverted|circular|ellip|reflector|director|printed|meander|triangular loop|radials?',s,re.I):return
 for k,r in [('blade',r'bow[ -]?tie'),('split',r'\bdipole\b'),('vertical',r'\bmonopole\b'),('ring',r'(rectangular|square|rect)[ -](wire )?loop')]:
  if re.search(r,s,re.I):return k
def draft(s,f,m,send):
 k=family(s)
 if not k:return
 props={a:dict(type='number') for a in ['totalLengthMM','widthMM','gapMM','wireRadiusMM']}
 props['axis']=dict(type='string',enum=['X','Y','Z'])
 schema=dict(type='object',properties=props,required=list(props),additionalProperties=False)
 prompt='Extract ONLY explicit millimetre dimensions. Missing numbers MUST be zero. axis is the wire direction, default X for dipoles and Z for monopoles. No commentary.'
 res=send('http://127.0.0.1:11434/api/chat',dict(model=m,think=False,stream=False,format=schema,messages=[dict(role='system',content=prompt),dict(role='user',content=s)],options=dict(num_ctx=2048,num_predict=170,temperature=0)),timeout=110)
 p=json.loads(res['message']['content'])
 L=299.792458/f
 def mm(key,word,default):
  match=re.search(r'(?i)(?:'+word+r')\s*(?:of|=|:)?\s*(\d+(?:\.\d+)?)\s*mm\b',s) or re.search(r'(?i)(\d+(?:\.\d+)?)\s*mm\s*(?:feed |center )?(?:'+word+r')\b',s)
  x=float(p[key])
  if match:x=float(match[1])
  else:x=default
  if not math.isfinite(x) or x<=0:x=default
  return round(x,6)
 gap=mm('gapMM','gap',L*.016)
 r=mm('wireRadiusMM','radius',min(gap/6,L*.0025))
 length=mm('totalLengthMM','length|span|long|height|tall',L*(.24 if k in ('ring','vertical') else .475))
 width=mm('widthMM','width|wide',length if k=='ring' else L*.26)
 axis=re.search(r'(?i)\b([xyz])(?:[ -]axis|\b)',s)
 j='XYZ'.index(axis[1].upper() if axis else p['axis']) if k=='split' else (2 if k=='vertical' else 0)
 a,b=-(gap/2),gap/2
 h=length/2;w=width/2
 need(length>gap>2*r or (k=='blade' and length>gap),'Increase the feed gap or reduce the wire radius.')
 parts=[]
 def pt(x):
  y=[0,0,0];y[j]=x;return y
 def wire(name,pts):parts.append(dict(name=name,type='wire',r=r,pts=pts))
 if k=='split':
  wire('Arm A',[pt(-h),pt(a)]);wire('Arm B',[pt(b),pt(h)])
 elif k=='vertical':
  a,b=0,gap;w=max(w,L*.25)
  parts.append(dict(name='Ground',type='box',a=[-w,-w,0],b=[w,w,0]))
  wire('Radiator',[pt(b),pt(b+length)])
 elif k=='blade':
  for d in [-1,1]:parts.append(dict(name='Flare '+str(d),type='polygon',normal=2,z=0,h=0,loss=0,pts=[[d*b,-gap/2],[d*h,-w],[d*h,w],[d*b,gap/2]]))
 else:
  wire('Open loop',[[a,0,0],[-h,0,0],[-h,width,0],[h,width,0],[h,0,0],[b,0,0]])
 parts.append(dict(type='port',name='Feed',a=pt(a),b=pt(b)))
 return dict(name={'ring':'Rectangular loop','vertical':'Grounded monopole','blade':'Bowtie','split':'Split dipole'}[k]+' / '+str(f)+' GHz',geometry=dict(parts=parts),assumptions=f'Ollama {m} extracted dimensions. Local synthesis, PEC in air, ideal 50 Ω feed. Length {length} mm, gap {gap} mm. Missing dimensions are initial wavelength estimates. Inspect orientation, width and every other constraint before use.')


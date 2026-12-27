"""Constrain coordinates of generated straight wire segments, never generate a topology."""
import re,math
from engine import need
def fit(parts,text,freq):
 def read(p):
  m=re.search(p,text,re.I)
  return float(m[1]) if m else None
 wires=[o for o in parts if o['type']=='wire']
 ports=[o for o in parts if o['type']=='port']
 if len(wires)!=2 or len(ports)!=1 or len(parts)!=3 or '[' in text or 'straight' not in text.lower():return ''
 if not re.search(r'cent(?:er|re)[ -]?(?:fed|feed|gap)',text,re.I):return ''
 gap=read(r'(\d+(?:\.\d+)?)\s*mm\s+(?:center\s+|feed\s+)?gap')
 if not gap:return ''
 axis=re.search(r'(?:along|parallel to)\s+(?:the )?([xyz])\b',text,re.I)
 points=[v for o in wires for v in o['pts']]
 varying=[i for i in range(3) if len({p[i] for p in points})>1]
 if len(varying)!=1:return ''
 k=varying[0];target='xyz'.index(axis[1].lower()) if axis else k
 arms=sorted(wires,key=lambda o:min(p[k] for p in o['pts']))
 span=read(r'(?:span|total length|overall length)\s*(?:of|=)?\s*(\d+(?:\.\d+)?)\s*mm')
 length=read(r'(\d+(?:\.\d+)?)\s*mm\s+(?:wire\s+)?arms')
 if length:span=2*length+gap
 if span is None and re.search(r'half[ -]?wave',text,re.I):span=299.792458/(freq*2)
 if not span:return ''
 need(span>gap,'Overall length must exceed the center gap.')
 radius=read(r'radius\s*(?:of|=)?\s*(\d+(?:\.\d+)?)\s*mm')
 def point(x):
  p=[0.,0.,0.];p[target]=round(x,8);return p
 for arm,(a,b) in zip(arms,[(-span/2,-gap/2),(gap/2,span/2)]):
  lo=min(p[k] for p in arm['pts']);hi=max(p[k] for p in arm['pts'])
  need(hi>lo,'Zero-length wire arm.')
  arm['pts']=[point(a+(b-a)*(p[k]-lo)/(hi-lo)) for p in arm['pts']]
  if radius:arm['r']=radius
 ports[0].update(a=point(-gap/2),b=point(gap/2))
 return f' Constrained generated arms to a {span:.4f} mm end-to-end span and a {gap:g} mm centered gap on {"XYZ"[target]}, centered at the origin. Verify and tune the electrical length.'

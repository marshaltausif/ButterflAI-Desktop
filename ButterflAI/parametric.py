from dimensions import resolve
from engine import build,need
import re,math
def trial(req):
 d=req['project'];key=req['key'];factor=req['factor']
 need(.5<=factor<=1.5,'Parameter range exceeds 50%')
 need(re.fullmatch('[a-zA-Z][a-zA-Z0-9_]*',key),'Invalid variable')
 defs=d['variables'].splitlines()
 found=False
 for i,line in enumerate(defs):
    name,sep,x=line.partition('=')
    if name.strip()==key:
        v=float(x)
        need(math.isfinite(v) and v!=0,'Choose a nonzero numeric constant')
        defs[i]=key+' = '+repr(v*factor);found=True
 need(found,'Variable not found')
 obj=d['objects'][0]
 out=resolve(dict(project=d,selected=0,variables='\n'.join(defs),formulas=obj.get('formulas',{})))['project']
 need(out['objects']!=d['objects'] or factor==1,'Variable did not change geometry or material. Link it to a field.')
 build(out)
 return out

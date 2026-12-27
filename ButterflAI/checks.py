import math,re,sqlite3,json
from pathlib import Path

def touches(o,x):
    if o['type']=='port' or o.get('er',0):return False
    eps=2e-6
    def line(a,b,r,cap=False):
        v=[j-i for i,j in zip(a,b)]
        t=sum((j-i)*k for i,j,k in zip(a,x,v))/(sum(k*k for k in v) or 1)
        if cap and not -eps<=t<=1+eps:return False
        return math.dist(x,[i+min(1,max(0,t))*k for i,k in zip(a,v)])<=r+eps
    if o['type']=='box':return all(min(a,b)-eps<=c<=max(a,b)+eps for a,b,c in zip(o['a'],o['b'],x))
    if o['type']=='cylinder':return line(o['a'],o['b'],o['r'],True)
    pts=o['pts']
    if o['type']=='wire':return any(line(a,b,o['r']) for a,b in zip(pts,pts[1:]))
    k=o.get('normal',2);x=[x[(k+i)%3] for i in (1,2,0)]
    if not o['z']-eps<=x[2]<=o['z']+o.get('h',0)+eps:return False
    x=x[:2];inside=False
    for a,b in zip(pts,pts[1:]+pts[:1]):
        if line(a,b,0):return True
        if (a[1]>x[1])!=(b[1]>x[1]) and x[0]<a[0]+(x[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):inside=not inside
    return inside

def check(objects,ports,pitch,warnings):
    if len({(tuple(a),tuple(b)) for a,b,j in ports})!=len(ports):raise ValueError('Duplicate port, remove overlapping feed')
    for i,(a,b,j) in enumerate(ports,1):
        for p in (a,b):
            if not any(touches(o,p) for o in objects):raise ValueError(f'Port {i} misses metal at {p} mm')
        if any(touches(o,[(u+v)/2 for u,v in zip(a,b)]) for o in objects):raise ValueError(f'Port {i} midpoint intersects metal')
    thin=[o['name'] for o in objects if o.get('r',1e8)*2<pitch]
    if thin:warnings.append('Diameter below nominal pitch. Check local mesh: '+', '.join(thin[:8]))

def trace(pts,axes):
    # Follow grid edges in order of crossings of the dual cell faces.
    out=[]
    for a,b in zip(pts,pts[1:]):
        p=[min(g,key=lambda u:abs(u-v)) for g,v in zip(axes,a)]
        if not out:out.append(p.copy())
        events=[]
        for i,(g,u,v) in enumerate(zip(axes,a,b)):
            for l,r in zip(g,g[1:]):
                m=(l+r)/2
                if min(u,v)<=m<max(u,v):events.append(((m-u)/(v-u),i,r if v>u else l))
        for _,i,y in sorted(events):
            p[i]=y
            if p!=out[-1]:out.append(p.copy())
    if len(out)<2:raise ValueError('Wire collapsed on grid')
    return out

def decay(lines):
    s='\n'.join(lines)
    if re.search(r'end-criteria of\s*-\s*5[0-9](?:\.\d+)?dB reached after',s,re.I):return True
    if 'before the end-criteria' in s:return False
    a=re.findall(r'Energy:.*?\(\s*-\s*([\d.]+)\s*dB',s)
    return bool(a and float(a[-1])>=49.9)

def record(folder,status):
    def read(name):
        p=folder/name
        return p.read_text(encoding='utf8',errors='replace') if p.exists() else None
    with sqlite3.connect(folder.parent/'history.sqlite',timeout=15) as db:
        db.execute('CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,status TEXT,project TEXT,result TEXT,log TEXT)')
        db.execute('INSERT OR REPLACE INTO runs VALUES(?,?,?,?,?)',(folder.name,status,read('project.json'),read('result.json'),read('solver.log')))


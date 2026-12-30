import sqlite3,json,math
def extent(objects):
    xyz=[[],[],[]]
    for o in objects:
        for p in o.get('pts') or (o['a'],o['b']):
            for j in range(3):
                v=p[j] if j<len(p) else o['z']
                xyz[j].extend((v-o.get('r',0),v+o.get('r',0)+(o.get('h',0) if j==2 else 0)))
    return max(max(a)-min(a) for a in xyz)
def search(home,req):
    lo,hi,match,maxDim=[float(req[k]) for k in ('lo','hi','match','maxDim')]
    if not 0<lo<hi or not -120<=match<=0 or not 0<maxDim:raise ValueError('Check band, maximum reflection and size')
    dbfile=home/'runs/history.sqlite'
    if not dbfile.exists():return []
    candidates=[]
    with sqlite3.connect(dbfile) as db:
        for folder,data in db.execute("SELECT id,result FROM runs WHERE status='done' AND result IS NOT NULL"):
            r=json.loads(data);p=r['project'];rows=r['rows']
            if r['warnings'] or p.get('boundary')=='closed' or rows[0][0]>lo or rows[-1][0]<hi:continue
            mm=extent(p['objects'])
            if mm>maxDim:continue
            a=r.get('radiation')
            if req.get('gain') is not None and (not a or not lo<=p['freq']<=hi or a['gain']<float(req['gain'])):continue
            j=2+p['active']
            idx=[k for k,x in enumerate(rows) if lo<=x[0]<=hi]
            if not idx:continue
            left=max(k for k,x in enumerate(rows) if x[0]<=lo)
            right=min(k for k,x in enumerate(rows) if x[0]>=hi)
            worst=max(row[j][2] for row in rows[left:right+1])
            candidates.append(dict(name=p['name'],id=folder,mm=mm,db=worst,passes=worst<=match,gain=a['gain'] if a else None,res=p['res']))
    return sorted(candidates,key=lambda x:(x['db'],-x['res']))[:25]


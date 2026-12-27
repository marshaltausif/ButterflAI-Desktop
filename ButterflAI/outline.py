"""Planar outline checks for the ButterflAI solver compiler."""
def validate(points,name):
    pts=[tuple(v) for v in points]
    if pts[0]==pts[-1]:pts.pop()
    if len(pts)<3 or len(set(pts))!=len(pts):
        raise ValueError(f'{name}: repeated polygon vertex')
    def cross(p,q,r):
        return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    edges=list(zip(pts,pts[1:]+pts[:1]))
    if not sum(cross(pts[0],a,b) for a,b in edges):
        raise ValueError(f'{name}: zero area or crossed outline')
    # Compare only edges with overlapping X and Y bounds.
    ordered=sorted((min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1]),i) for i,(a,b) in enumerate(edges))
    active=[]
    for lo,hi,bottom,top,i in ordered:
        a,b=edges[i]
        active=[s for s in active if s[0]>=lo]
        for _,y,z,j in active:
            if z<bottom or y>top or abs(i-j) in (1,len(edges)-1):continue
            c,d=edges[j]
            if cross(a,b,c)*cross(a,b,d)<=0 and cross(c,d,a)*cross(c,d,b)<=0:
                raise ValueError(f'{name}: polygon edges {i+1} and {j+1} intersect')
        active.append((hi,bottom,top,i))

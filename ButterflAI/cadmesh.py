import math,json
import numpy as np

class ResolutionLimit(ValueError):
    pass
def strips(v,faces,step):
    if not .001<=step<=1000 or v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all():raise ValueError('Invalid tessellation or pitch.')
    if not 1<=len(faces)<=100000:raise ValueError('Simplify the tessellation first.')
    lo=v.min(axis=0);hi=v.max(axis=0)
    size=np.ceil((hi-lo)/step).astype(int)
    if max(size)>200:raise ResolutionLimit(f'Need {max(size)} bins on one axis. Use at least {math.ceil(max(hi-lo)*5000)/1000000:g} mm pitch or split the solid. Check thin features again.')
    if np.any(size<1):raise ValueError('Zero volume. Use an axis-aligned metal sheet.')
    h=(hi-lo)/size;lines={}
    for tri in faces:
        a,b,c=(v[list(tri)]-lo)/h
        u=b-a;w=c-a;det=u[1]*w[2]-u[2]*w[1]
        if abs(det)<1e-10:continue
        for y in range(max(0,int(min(a[1],b[1],c[1]))),min(size[1],int(max(a[1],b[1],c[1]))+1)):
            for z in range(max(0,int(min(a[2],b[2],c[2]))),min(size[2],int(max(a[2],b[2],c[2]))+1)):
                r=y+.50000013-a[1];s=z+.50000023-a[2]
                j=(r*w[2]-s*w[1])/det;k=(s*u[1]-r*u[2])/det
                if j>=0 and k>=0 and j+k<=1:lines.setdefault((y,z),[]).append(round(float(a[0]+j*u[0]+k*w[0]),8))
    boxes=[]
    for (y,z),hits in lines.items():
        hits=sorted(set(hits))
        if len(hits)%2:raise ValueError('Ambiguous surface. Change pitch.')
        for l,r in zip(hits[::2],hits[1::2]):
            if round(l)>=round(r):continue
            boxes.append(dict(type='box',name='Solid '+str(len(boxes)+1),er=0,a=(lo+h*[round(l),y,z]).round(7).tolist(),b=(lo+h*[round(r),y+1,z+1]).round(7).tolist()))
    for axis in (1,2):
        grouped={}
        for o in boxes:
            key=tuple(o[k][i] for k in ('a','b') for i in range(3) if i!=axis)
            grouped.setdefault(key,[]).append(o)
        boxes=[]
        for items in grouped.values():
            last=None
            for o in sorted(items,key=lambda b:b['a'][axis]):
                if last and last['b'][axis]==o['a'][axis]:last['b'][axis]=o['b'][axis]
                else:boxes.append(o);last=o
    if not 1<=len(boxes)<=1100:raise ValueError('Adjust pitch. Need 1–1100 solver strips.')
    stripVolume=sum(math.prod(b-a for a,b in zip(o['a'],o['b'])) for o in boxes)
    return boxes,stripVolume

def convert(file,pitch,row):
    if file.stat().st_size>24000000:raise ValueError('Simplify this CAD body before meshing.')
    data=json.loads(file.read_text())
    v=np.asarray(data['vertices'],float)
    faces=data['faces']
    boxes,volume=strips(v,faces,pitch)
    if 'sheetAxis' in row:
        k=row['sheetAxis']
        for b in boxes:
            b['a'][k]=b['b'][k]=row['sheetAt']
        if 'holes' in row:
            from scipy.ndimage import label
            u,w=(k+1)%3,(k+2)%3
            axes=[sorted({b[key][j] for key in ('a','b') for b in boxes}) for j in (u,w)]
            mask=np.zeros([len(xs)+1 for xs in axes],dtype=bool)
            for b in boxes:
                indices=[slice(axis.index(b['a'][j])+1,axis.index(b['b'][j])+1) for axis,j in zip(axes,(u,w))]
                mask[tuple(indices)]=True
            if label(mask)[1]!=1 or label(~mask)[1]-1!=row['holes']:raise ValueError('CAD sheet topology changed. Reduce pitch to preserve slots and holes.')
        volume/=data['depth']
    exact=row['measure']
    return dict(objects=boxes,volume=exact,stripVolume=volume)

import sys,subprocess,math,xml.etree.ElementTree as ET
from pathlib import Path
def halfpower(cut,k):
 # Closed great circle, without a duplicate endpoint.
 if len(cut)<4 or max(cut)<=0:return None
 level=float(cut[k])/2
 width=0.
 for step in (-1,1):
    last=float(cut[k])
    for i in range(1,len(cut)):
        value=float(cut[(k+step*i)%len(cut)])
        if value<level:
            width+=i-1+(last-level)/(last-value)
            break
        last=value
    else:return None
 return round(width*360/len(cut),1)
def widths(p):
 import numpy as np
 p=np.asarray(p)
 if p.shape!=(73,37):raise ValueError('Expected a 5-degree angular grid')
 i,j=map(int,np.unravel_index(p.argmax(),p.shape))
 cut=lambda n:np.r_[p[n],p[(n+36)%72,-2:0:-1]]
 cuts=[cut(0),cut(18)]
 return dict(width=halfpower(cut(i),j),principal=[halfpower(c,int(c.argmax())) for c in cuts])
def compute(folder,d,exe):
 import h5py,numpy as np
 root=ET.Element('nf2ff',freq=str(d['freq']*1e9),Outfile='pattern.h5',LegacyHDF5='1',NumThreads='1')
 for name,n in [('theta',37),('phi',73)]:ET.SubElement(root,name).text=','.join(str(math.radians(i*5)) for i in range(n))
 for i in range(6):ET.SubElement(root,'Planes',E_Field=f'E{i}.h5',H_Field=f'H{i}.h5')
 ET.ElementTree(root).write(folder/'pattern.xml')
 with (folder/'pattern.log').open('w') as fp:subprocess.run([str(Path(exe).with_name('nf2ff.exe')),'pattern.xml'],cwd=folder,stdout=fp,stderr=subprocess.STDOUT,timeout=120,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

 with h5py.File(folder/'pattern.h5') as h:
    data=h['nf2ff'];power=float(data.attrs['Prad'][0]);direct=float(data.attrs['Dmax'][0])
    p=data['P_rad/FD/f0'][:];p=p/p.max()
    def field(n):return data[n+'/FD/f0_real'][:]+1j*data[n+'/FD/f0_imag'][:]
    a,b=field('E_theta'),field('E_phi')
    peak=np.unravel_index(p.argmax(),p.shape)
    u,v=abs(a[peak]+1j*b[peak]),abs(a[peak]-1j*b[peak])
    ar=20*math.log10((u+v)/max(abs(u-v),1e-60))
    cut=np.r_[p[peak[0]],p[(peak[0]+36)%72,-2:0:-1]]
    k=peak[1]
    beams=widths(p)
 def ft(n):
    t,x=np.loadtxt(folder/(n+str(d.get('active',1))),comments='%',unpack=True)
    return 2*(t[1]-t[0])*sum(x*np.exp(-2j*math.pi*d['freq']*1e9*t))
 voltage,current=ft('u'),ft('i')
 if [o for o in d['objects'] if o['type']=='port'][d.get('active',1)-1].get('symmetric'):
    voltage=(voltage+ft('um'))/2
    current+=ft('im')
 accepted=.5*(voltage*current.conjugate()).real
 incident=abs(voltage+d['z0']*current)**2/(8*d['z0'])
 def plane(name):
    with h5py.File(folder/(name+'.h5')) as h:
        x=np.linalg.norm(h['FieldData/FD/f0'][:],axis=0).squeeze().T[::-1]
        return np.round(20*np.log10(np.maximum(x/max(float(x.max()),1e-30),1e-4)),1).tolist()
 with h5py.File(folder/'slice.h5') as h:
    comps=h['FieldData/FD/f0'][:]
    axis=int(np.argmax(np.sum(abs(comps)**2,axis=(1,2,3))))
    e=comps[axis].squeeze().T[::-1]
    e=e/max(float(abs(e).max()),1e-30)
    phase=dict(axis='XYZ'[axis],re=e.real.round(7).tolist(),im=e.imag.round(7).tolist())
 return dict(phase=phase,dBi=10*math.log10(direct),gain=10*math.log10(direct*power/incident),efficiency=float(power/accepted),axial=float(ar),**beams,pattern=np.round(p,6).tolist(),electric=plane('slice'),current=plane('current'))


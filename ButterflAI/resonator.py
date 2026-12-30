from pathlib import Path
import math,subprocess,xml.etree.ElementTree as ET
import numpy as np
from engine import tag,ends
def cavity(d,exe):
    a,b,l=[float(d[k]) for k in ('a','b','length')]
    f=299792458000/2*math.hypot(1/a,1/b)
    root=ET.Element('openEMS')
    fd=tag(root,'FDTD',NumberOfTimesteps=6500,endCriteria='1e-8',f_max=1.3*f)
    tag(fd,'Excitation',Type=0,f0=f,fc=.25*f)
    tag(fd,'BoundaryCond',**{k+i:'PEC' for k in 'xyz' for i in ('min','max')})
    cs=tag(root,'ContinuousStructure',CoordSystem=0)
    grid=tag(cs,'RectilinearGrid',DeltaUnit=.001,CoordSystem=0)
    gs=[np.linspace(0,v,2*math.ceil(v/(a/14))+1) for v in (a,b,l)]
    for g,ax in zip(gs,'XYZ'):tag(grid,ax+'Lines',Qty=len(g)).text=','.join(map(str,g))
    props=tag(cs,'Properties')
    def line(t,name,p,q,**kw):
        obj=tag(props,t,Name=name,**kw)
        ends(tag(tag(obj,'Primitives'),'Box',Priority=100),p,q)
    line('Excitation','pulse',[a*.485,b*.48,l*.42],[a*.515,b*.52,l*.58],Type=0,Excite='0,0,1')
    line('ProbeBox','sample',[a*.4,b/2,0],[a*.4,b/2,l],Type=0,Weight=-1)
    ET.ElementTree(root).write('cavity.xml')
    with open('cavity.log','w') as out:subprocess.run([exe,'cavity.xml','--numThreads=2'],stdout=out,stderr=subprocess.STDOUT,check=True,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    t,u=np.loadtxt('sample',comments='%',unpack=True)
    y=u[len(u)//4:];count=2**math.ceil(math.log2(len(y)*16))
    spec=np.abs(np.fft.rfft(np.hanning(len(y))*y,count))
    k=np.argmax(spec[1:])+1
    if spec[k]==0:raise ValueError('No resonator signal')
    freq=np.fft.rfftfreq(count,t[1]-t[0])[k]/1e9
    return dict(fdtd=freq,cycles=float((t[-1]-t[len(u)//4])*freq*1e9),samples=len(t))

if __name__=='__main__':
    import json,studio
    Path('cavity.json').write_text(json.dumps(cavity(json.loads(Path('request.json').read_text()),studio.EXE)))

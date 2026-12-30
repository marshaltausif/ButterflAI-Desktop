"""Native openEMS TE10 uniform guide. Executed only in the embedded Python environment."""
import os,sys,json,math
from pathlib import Path
home=Path(__file__).resolve().parent
os.environ['CSXCAD_INSTALL_PATH']=str(home.parent/'solver/openEMS')
import numpy as np
from openEMS import openEMS
from CSXCAD import ContinuousStructure
d=json.loads(Path('request.json').read_text())
a,b,l=[float(d[k]) for k in ('a','b','length')]
cutoff=299.792458/(2*a)
f=float(d['GHz'])
if not cutoff*1.08<f<min(2,a/b)*cutoff/1.06:raise ValueError('Choose a single-mode center above cutoff with 5% band margin')
step=299.792458/f/22
if not 40*step<=l<=220*step:raise ValueError('Guide length must span 40–220 grid steps')
fd=openEMS(NrTS=12000,EndCriteria=1e-6)
fd.SetGaussExcite(f*1e9,.08*f*1e9)
fd.SetBoundaryCond([0,0,0,0,3,3])
cs=ContinuousStructure();fd.SetCSX(cs)
g=cs.GetGrid();g.SetDeltaUnit(.001)
g.AddLine('x',np.linspace(0,a,1+math.ceil(a/step)))
g.AddLine('y',np.linspace(0,b,1+max(7,math.ceil(b/step))))
nz=math.ceil(l/step);g.AddLine('z',np.linspace(0,l,nz+1))
ports=[]
for j in [0,1]:
    offset=lambda k:l*(k/nz if j==0 else 1-k/nz)
    ports.append(fd.AddRectWaveGuidePort(j,[0,0,offset(10)],[a,b,offset(15)],'z',a*.001,b*.001,'TE10',1-j))
cs.Write2XML(str(Path('guide.xml').absolute()))
fd.Run(str(Path.cwd()),cleanup=False,numThreads=2)
freq=np.linspace(.95*f,1.05*f,101)*1e9
for p in ports:p.CalcPort(str(Path.cwd()),freq)
s11=ports[0].uf_ref/ports[0].uf_inc
s21=ports[1].uf_ref/ports[0].uf_inc
dist=l*(nz-30)/nz
beta=2*np.pi*np.sqrt((freq/1e9)**2-cutoff**2)/299.792458
phase=np.unwrap(np.angle(s21))
ratio=-np.polyfit(beta,phase,1)[0]/dist
rows=[[float(x/1e9),float(y.real),float(y.imag),float(z.real),float(z.imag)] for x,y,z in zip(freq,s11,s21)]
out=dict(samples=rows,ghz=f,reflection=float(20*np.log10(abs(s11[50]))),transmission=float(20*np.log10(abs(s21[50]))),planeDistance=dist,phaseSlopeRatio=float(ratio))
Path('guide.json').write_text(json.dumps(out,allow_nan=False))


import os,json,math
from pathlib import Path
home=Path(__file__).resolve().parent
os.environ['CSXCAD_INSTALL_PATH']=str(home.parent/'solver/openEMS')
import numpy as np
from openEMS import openEMS
from CSXCAD import ContinuousStructure
d=json.loads(Path('request.json').read_text())
w,h,er,L,s,f=[float(d[k]) for k in ['width','height','er','length','stub','GHz']]
if not (.2<=w<=12 and .1<=h<=5 and 1<=er<=15 and 20<=L<=200 and 0<s<=60 and .3<=f<=20):raise ValueError('Check line dimensions and frequency')
freq=np.linspace(.8*f,1.2*f,101)*1e9
base=Path.cwd()
def solve(stub):
 root=base/('loaded' if stub else 'through');root.mkdir()
 fd=openEMS(NrTS=30000,EndCriteria=1e-5)
 fd.SetGaussExcite(f*1e9,.24*f*1e9)
 fd.SetBoundaryCond(['PML_8','PML_8','MUR','MUR','PEC','MUR'])
 cs=ContinuousStructure();fd.SetCSX(cs)
 g=cs.GetGrid();g.SetDeltaUnit(.001)
 dx=min(L/88,299.792458/(f*1.25*18*math.sqrt(er)))
 if L/dx>300 or s/dx>150:raise ValueError('Line too large for this screening tool')
 y=5*w+s
 for ax in 'xy':
    g.AddLine(ax,np.linspace(-w/2,w/2,5));g.AddLine(ax,[-L/2,L/2] if ax=='x' else [-y,y,w/2+s])
    g.SmoothMeshLines(ax,dx,ratio=1.5)
 g.AddLine('z',np.linspace(0,h,5));g.AddLine('z',h*7);g.SmoothMeshLines('z',dx,ratio=1.5)
 if math.prod(len(g.GetLines(k)) for k in 'xyz')>1600000:raise ValueError('Reduce dimensions')
 sub=cs.AddMaterial('Laminate',epsilon=er)
 sub.AddBox([-L/2,-y,0],[L/2,y,h],priority=1)
 metal=cs.AddMetal('CuIdeal')
 if stub:metal.AddBox([-w/2,0,h],[w/2,w/2+s,h],priority=10)
 ports=[fd.AddMSLPort(i+1,metal,[sign*L/2,-w/2,h],[0,w/2,0],'x','z',excite=-1 if not i else 0,FeedShift=11*dx,MeasPlaneShift=L/5,priority=10) for i,sign in enumerate((-1,1))]
 cs.Write2XML(str(root/'line.xml'))
 fd.Run(str(root),cleanup=False,numThreads=2)
 for port in ports:port.CalcPort(str(root),freq,ref_impedance=50)
 return ports[0].uf_ref/ports[0].uf_inc,ports[1].uf_ref/ports[0].uf_inc
_,ref=solve(False);s11,s21=solve(True)
if min(abs(ref))<.05:raise ValueError('Through transmission too low')
def db(z):return float(20*np.log10(max(abs(z),1e-12)))
result=dict(type='Microstrip',reflection=db(s11[50]),transmission=db(s21[50]),normalized=db(s21[50]/ref[50]),samples=[[float(x/1e9),float(a.real),float(a.imag),float(b.real),float(b.imag),float(v.real),float(v.imag),float(q.real),float(q.imag)] for x,a,b,v,q in zip(freq,s11,s21,ref,s21/ref)])
(base/'line.json').write_text(json.dumps(result,allow_nan=False))


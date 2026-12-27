"""S[frequency, receiver, drive], real reference impedance, GHz."""
def analyze(data):
 import skrf as rf,numpy as np
 s=np.asarray(data['s'],dtype=float)
 f=np.asarray(data['ghz'],dtype=float)
 z0=float(data['z0'])
 if s.ndim!=4 or s.shape!=(101,s.shape[1],s.shape[1],2) or not 1<=s.shape[1]<=32 or f.shape!=(101,) or not np.all(np.isfinite(f)) or not np.all(np.diff(f)>0) or not np.all(np.isfinite(s)) or not 1<=z0<=500:raise ValueError('Check network dimensions, frequencies and impedance')
 a=s[...,0]+1j*s[...,1]
 n=rf.Network(frequency=rf.Frequency.from_f(f,unit='ghz'),s=a,z0=z0)
 def c(x):return np.stack([x.real,x.imag],axis=-1).tolist()
 singular=np.linalg.svd(a,compute_uv=False)[:,0]
 return dict(version=rf.__version__,z=c(n.z),y=c(n.y),peak=float(max(singular)),reciprocity=float(np.max(np.abs(n.reciprocity))),condition=float(max(np.max(np.linalg.cond(np.eye(n.nports)+q*a)) for q in [-1,1])))


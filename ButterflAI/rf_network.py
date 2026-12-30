"""S[frequency, receiver, drive], real reference impedance, GHz."""
def analyze(data):
 import numpy as np
 s=np.asarray(data['s'],dtype=float)
 f=np.asarray(data['ghz'],dtype=float)
 z0=float(data['z0'])
 if s.ndim!=4 or s.shape!=(101,s.shape[1],s.shape[1],2) or not 1<=s.shape[1]<=32 or f.shape!=(101,) or not np.all(np.isfinite(f)) or not np.all(np.diff(f)>0) or not np.all(np.isfinite(s)) or not 1<=z0<=500:raise ValueError('Check network dimensions, frequencies and impedance')
 a=s[...,0]+1j*s[...,1]
 identity=np.eye(a.shape[1])
 plus,minus=identity+a,identity-a
 if not np.isfinite(np.linalg.cond(plus)).all() or not np.isfinite(np.linalg.cond(minus)).all():raise ValueError('Infinite Z or Y at a singular open or short. Inspect S directly.')
 z=z0*np.linalg.solve(minus,plus)
 y=np.linalg.solve(plus,minus)/z0
 def c(x):return np.stack([x.real,x.imag],axis=-1).tolist()
 singular=np.linalg.svd(a,compute_uv=False)[:,0]
 return dict(version='NumPy '+np.__version__,z=c(z),y=c(y),peak=float(max(singular)),reciprocity=None if a.shape[1]==1 else float(np.max(np.abs(a-a.transpose(0,2,1)))),condition=float(max(np.max(np.linalg.cond(identity+q*a)) for q in [-1,1])))


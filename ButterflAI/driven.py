"""Experimental single-feed Maxwell FEM on Gmsh tetrahedra, SI units, exp(+jwt)."""
from pathlib import Path
import sys,math,json,os
sys.path.insert(0,str(Path(__file__).resolve().parent/'femlibs'))
import gmsh as g
import numpy as np
from scipy.sparse.linalg import spsolve
from skfem import MeshTet,Basis,FacetBasis,ElementTetN1,BilinearForm,asm
from skfem.helpers import dot,curl

@BilinearForm
def stiffness(u,v,w):return dot(curl(u),curl(v))
@BilinearForm
def mass(u,v,w):return dot(u,v)
@BilinearForm
def impedance(u,v,w):return dot(u,v)-dot(w.n,u)*dot(w.n,v)

def require(ok,msg):
 if not ok:raise ValueError(msg)

def mesh(d,n,pad):
 m=g.model;m.add('Driven');occ=m.occ
 lam=299.792458/d['freq']
 tools=[];port=None;materials=[]
 for o in d['objects']:
    t=o['type']
    require(not o.get('sigma',0),'Finite conductivity unsupported in this FEM path')
    if t=='port':
        require(port is None,'FEM needs one lumped feed')
        port=o;continue
    require(t in ('box','polygon'),'FEM supports sheets and dielectric boxes. Convert curved geometry first.')
    if t=='box':
        a=np.minimum(o['a'],o['b']);b=np.maximum(o['a'],o['b']);u=b-a
        if o['er']:
            require(np.all(u>0),'Dielectric must occupy volume')
            tools.append((3,occ.addBox(*a,*u)));materials.append(o);continue
        require(sum(u==0)==1,'Only PEC sheets are supported as metal in this FEM solver')
        i,j=np.where(u>0)[0];v=a.copy();v[i]=b[i];w=a.copy();w[j]=b[j]
        pts=[a,v,b,w]
    else:
        require(not o['er'] and not o.get('h',0),'Use unextruded PEC polygon sheets')
        pts=[[*p,o['z']] for p in o['pts']]
        if pts[0]==pts[-1]:pts.pop()
    tags=[occ.addPoint(*p) for p in pts]
    loop=occ.addCurveLoop([occ.addLine(i,j) for i,j in zip(tags,tags[1:]+tags[:1])])
    tools.append((2,occ.addPlaneSurface([loop])));materials.append(None)
 require(port is not None and any(x is None for x in materials),'Include PEC sheets and one lumped port')
 a,b=[np.array(port[k],float) for k in ['a','b']]
 feed=occ.addLine(occ.addPoint(*a),occ.addPoint(*b))
 occ.synchronize()
 box=np.array(m.getBoundingBox(-1,-1)).reshape(2,3)
 margin=lam*pad if d.get('boundary')!='closed' else float(d.get('clearance',20))
 dims=box[1]-box[0]+2*margin
 require(np.prod(dims/(lam/n))<750,'FEM grid too large. Reduce resolution or domain.')
 outer=occ.addBox(*(box[0]-margin),*dims)
 _,mapped=occ.fragment([(3,outer)],tools+[(1,feed)])
 occ.synchronize()
 for key,value in [('General.NumThreads',2),('Mesh.MeshSizeFromPoints',0),('Mesh.MeshSizeFromCurvature',0),('Mesh.MeshSizeMax',lam/n),('Mesh.MeshSizeMin',lam/n*.12)]:
    g.option.setNumber(key,value)
 # Resolve geometry close to the feed and metal instead of sizing only by wavelength.
 gap=float(np.linalg.norm(a-b))
 focus=min(lam/n*.28,gap*6/n)
 require(focus>lam/1000,'Gap too small for this bounded FEM study.')
 g.option.setNumber('Mesh.MeshSizeMin',focus)
 f=m.mesh.field
 dist=f.add('Distance')
 f.setNumbers(dist,'CurvesList',[j for dim,j in mapped[-1] if dim==1])
 size=f.add('Threshold')
 for k,val in [('InField',dist),('SizeMin',focus),('SizeMax',lam/n),('DistMin',gap*1.5),('DistMax',lam*.21)]:f.setNumber(size,k,val)
 f.setAsBackgroundMesh(size)
 g.option.setNumber('Mesh.MeshSizeExtendFromBoundary',0)
 m.mesh.generate(3)
 g.write('driven.msh')
 ids,xyz,_=m.mesh.getNodes();xyz=xyz.reshape(-1,3)*.001
 require(len(ids)<2500,'FEM node budget exceeded. Reduce density.')
 lookup=np.zeros(int(max(ids))+1,dtype=int);lookup[ids]=np.arange(len(ids))
 def entities(tags,dim,typ,k):
    parts=[lookup[m.mesh.getElementsByType(typ,tag)[1]].reshape(-1,k) for j,tag in tags if j==dim]
    require(len(parts)>0,'Lost a tagged CAD entity during fragmentation')
    return np.vstack(parts)
 tetIDs,t=m.mesh.getElementsByType(4);tet=lookup[t].reshape(-1,4)
 mat=np.ones(len(tet),complex);idx={v:i for i,v in enumerate(tetIDs)}
 metal=[]
 for o,targets in zip(materials,mapped[1:-1]):
    if o is None:metal.append(entities(targets,2,2,3))
    else:
        for dim,tag in targets:
            require(dim==3,'Unresolved material')
            it=[idx[k] for k in m.mesh.getElementsByType(4,tag)[0]]
            require(len(it)>0 and np.all(mat[it]==1),'Overlapping or lost dielectric region')
            mat[it]=o['er']*(1-1j*o.get('loss',0))
 source=entities(mapped[-1],1,1,2)
 return MeshTet(xyz.T,tet.T),np.vstack(metal),source,b-a,mat

def solve(d,n=6,pad=.28):
 require(4<=n<=12 and .2<=pad<=.6 and len(d['objects'])<=100,'Use 4–12 cells per wavelength, 0.2–0.6 λ clearance and ≤100 parts.')
 g.initialize();g.option.setNumber('General.Terminal',0)
 try:mesh3,metal,source,axis,mat=mesh(d,n,pad)
 finally:g.finalize()
 basis=Basis(mesh3,ElementTetN1(),intorder=2)
 require(basis.N<11500,'FEM edge budget exceeded. Reduce resolution.')
 edges={tuple(sorted(v)):i for i,v in enumerate(mesh3.edges.T)}
 def dof(a,b):return basis.dofs.edge_dofs[0,edges[tuple(sorted((a,b)))]]
 fixed=np.unique([dof(t[i],t[(i+1)%3]) for t in metal for i in range(3)])
 load=np.zeros(basis.N)
 for a,b in source:
    lo,hi=sorted((a,b));load[dof(lo,hi)]=np.sign(axis@(mesh3.p[:,hi]-mesh3.p[:,lo]))
 require(not np.any(load[fixed]),'PEC shorts the source')
 require(len(set(source.ravel())&set(metal.ravel()))==2,'Feed must touch a meshed PEC surface at both ends')
 k=2*np.pi*d['freq']*1e9/299792458
 A=asm(stiffness,basis).astype(complex)
 for value in np.unique(mat):
    A-=k*k*value*asm(mass,basis.with_elements(np.where(mat==value)[0]))
 if d.get('boundary')=='closed':fixed=np.union1d(fixed,basis.get_dofs().all())
 else:A+=1j*k*asm(impedance,FacetBasis(mesh3,ElementTetN1(),intorder=2))
 free=np.setdiff1d(np.arange(basis.N),fixed)
 L=A[free][:,free].tocsc();rhs=1j*k*376.730313668*load[free]
 e=spsolve(L,rhs)
 z=load[free]@e
 residual=np.linalg.norm(L@e-rhs)/np.linalg.norm(rhs)
 require(np.isfinite(z) and residual<1e-6,'FEM linear solution failed residual tolerance')
 s=(z-d['z0'])/(z+d['z0'])
 out=dict(ghz=d['freq'],nodes=mesh3.nvertices,tets=mesh3.nelements,edges=basis.N,residual=float(residual),R=float(z.real),X=float(z.imag),db=float(20*math.log10(max(abs(s),1e-12))),re=float(s.real),im=float(s.imag),density=n,clearance=pad)
 return out
if __name__=='__main__':
 req=json.loads(Path('request.json').read_text())
 out=solve(req['project'],req['density'],req['clearance'])
 Path('response.json').write_text(json.dumps(out,default=int))



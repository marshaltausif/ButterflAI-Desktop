"""Air-filled PEC guide and cavity reference problems. Dimensions in mm."""
import sys,json,math,os,subprocess,tempfile
from pathlib import Path
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home/'femlibs'))
import numpy as np
from scipy.sparse.linalg import eigsh
from skfem import MeshTri, MeshTet, Basis, ElementTriP1, ElementTetN1, BilinearForm, asm
from skfem.helpers import dot,curl
from skfem.models.poisson import laplace,mass
import gmsh
c=299.792458
@BilinearForm
def stiffness(u,v,w):return dot(curl(u),curl(v))
@BilinearForm
def metric(u,v,w):return dot(u,v)
def mesh(a,b,l,h,step=False):
    gmsh.initialize()
    try:
        gmsh.option.setNumber('General.Terminal',0)
        gmsh.option.setNumber('General.NumThreads',2)
        m=gmsh.model;m.add('ButterflAI')
        if step:m.occ.importShapes('part.step')
        elif l:m.occ.addBox(0,0,0,a,b,l)
        else:m.occ.addRectangle(0,0,0,a,b)
        m.occ.synchronize()
        gmsh.option.setNumber('Mesh.MeshSizeFromPoints',0)
        gmsh.option.setNumber('Mesh.MeshSizeMax',h)
        gmsh.option.setNumber('Mesh.MeshSizeMin',.85*h)
        m.mesh.generate(3 if l else 2)
        ids,coords,_=m.mesh.getNodes()
        xyz=coords.reshape(-1,3)
        lookup=np.zeros(max(ids.tolist())+1,dtype=int);lookup[ids]=np.arange(len(ids))
        _,tet=m.mesh.getElementsByType(4 if l else 2)
        cells=lookup[tet].reshape(-1,4 if l else 3)
        if not len(cells):raise ValueError('No volume elements')
        gmsh.write('mesh.msh')
        _,face=m.mesh.getElementsByType(2)
        triangles=lookup[face].reshape(-1,3)
        return xyz,cells,triangles
    finally:gmsh.finalize()
def solve(d):
    a,b,l=[float(d[k]) for k in ('a','b','length')]
    if not 1<=b<=a<=500 or not 1<=l<=1000 or a/b>6:raise ValueError('Width ≥ height, aspect ratio ≤ 6, dimensions in mm')
    cavity=d.get('case')=='cavity'
    if cavity and (l>b or a/l>6):raise ValueError('For TM110 use length ≤ height and width ≤ 6 × length')
    f=c/2*math.hypot(1/a,1/b if cavity else 0)
    rows=[]
    for n in ([5,8,11] if cavity else [8,16,32]):
        xyz,cells,tri=mesh(a,b,l if cavity else 0,a/n)
        if cavity:
            basis=Basis(MeshTet(xyz.T,cells.T),ElementTetN1())
            keep=basis.complement_dofs(basis.get_dofs())
            A=asm(stiffness,basis)[keep][:,keep];B=asm(metric,basis)[keep][:,keep]
            # Shift below the lowest physical mode to avoid the curl nullspace.
            ev,_=eigsh(A,k=3,M=B,sigma=.75*(2*math.pi*f/c)**2)
            val=min(v for v in ev if v>1e-7)
        else:
            basis=Basis(MeshTri(xyz[:,:2].T,cells.T),ElementTriP1())
            ev,_=eigsh(asm(laplace,basis),k=4,M=asm(mass,basis),sigma=-1e-6)
            val=sorted(ev)[1]
        pred=c*math.sqrt(val)/(2*math.pi)
        rows.append([len(cells),pred,100*abs(pred/f-1)])
    return dict(rows=rows,reference=f,points=xyz.round(6).tolist(),triangles=tri.tolist(),elements=len(cells),type='TM110' if cavity else 'TE10')
if __name__=='__main__':
    d=json.loads(Path('request.json').read_text())
    if d.get('case')=='step':
        import base64
        Path('part.step').write_bytes(base64.b64decode(d['step'],validate=True))
        h=float(d['mm'])
        if not .01<=h<=1e4:raise ValueError('Invalid mesh spacing')
        # Set a lower bound on element size relative to part extent.
        gmsh.initialize()
        try:
            gmsh.option.setNumber('General.Terminal',0)
            gmsh.model.occ.importShapes('part.step');gmsh.model.occ.synchronize()
            box=gmsh.model.getBoundingBox(-1,-1)
            if max(np.subtract(box[3:],box[:3]))/h>40:raise ValueError('Use a coarser spacing, at most 40 across this part')
        finally:gmsh.finalize()
        xyz,cells,tri=mesh(1,1,1,h,True)
        out=dict(points=xyz.round(6).tolist(),triangles=tri.tolist(),elements=len(cells),type='STEP')
    else:out=solve(d)
    import base64
    out['msh']=base64.b64encode(Path('mesh.msh').read_bytes()).decode()
    Path('answer.json').write_text(json.dumps(out))


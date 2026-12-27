"""Bounded, local, three-pass study. Never substitute a different solver."""
from pathlib import Path
import json,sys,tempfile,time,os,subprocess,threading,sqlite3
from engine import build
guard=threading.Lock()
home=Path(__file__).resolve().parent
def execute(req):
 if not guard.acquire(False):raise ValueError('Another FEM study is running.')
 try:
    d=req['project'];xml,info=build(d)
    if not all(o['type'] in ('port','polygon','box') for o in d['objects']):raise ValueError('Experimental driven FEM accepts PEC sheets and dielectric boxes only.')
    if info['ports']!=1:raise ValueError('Select one lumped feed for this experiment.')
    root=home/'studies';root.mkdir(exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='Driven-'+time.strftime('%Y%m%d-%H%M%S-'),dir=root))
    (folder/'project.json').write_text(json.dumps(d,indent=2))
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    results=[]
    n=int(req.get('density',10));pad=float(req.get('clearance',.28))
    if n not in (8,10,12) or not .2<=pad<=.5:raise ValueError('Check mesh density and clearance')
    study=[(density,pad) for density in [n-4,n-2,n]]
    if d.get('boundary')!='closed':study.append((n,pad+.08))
    for i,(density,padding) in enumerate(study):
        f=folder/str(i);f.mkdir()
        (f/'request.json').write_text(json.dumps(dict(project=d,density=density,clearance=padding)))
        run=subprocess.run([sys.executable,str(home/'driven.py')],cwd=f,capture_output=True,env=env,timeout=150,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        log=(run.stdout+run.stderr).decode(errors='replace')
        (f/'solver.log').write_text(log,encoding='utf8')
        if run.returncode:raise ValueError(log.strip().splitlines()[-1] if log.strip() else 'FEM process failed')
        r=json.loads((f/'response.json').read_text())
        if results:
            last=results[-1];r['delta']=abs(complex(r['re']-last['re'],r['im']-last['im']))
        results.append(r)
    out=dict(folder=folder.name,rows=results,stable=all(row['delta']<.02 for row in results[1:]) and all(row['R']>=-1e-7 for row in results))
    (folder/'result.json').write_text(json.dumps(out,indent=2))
    return out
 finally:guard.release()

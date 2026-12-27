from pathlib import Path
import json,sys,subprocess,tempfile,sqlite3,os,time,threading
HOME=Path(__file__).resolve().parent
busy=threading.Lock()
def execute(d,exe):
    if not busy.acquire(False):raise ValueError('Another modal study is running')
    try:
        root=HOME/'studies';root.mkdir(exist_ok=True)
        folder=Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'),dir=root))
        (folder/'request.json').write_text(json.dumps(d))
        def launch(script,py=sys.executable):
            env=dict(os.environ,OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MPLCONFIGDIR=str(folder/'mpl'))
            p=subprocess.run([str(py),str(HOME/script)],cwd=folder,timeout=240,capture_output=True,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            log=p.stdout+p.stderr
            (folder/(script+'.log')).write_bytes(log)
            if p.returncode:raise ValueError(log.decode(errors='replace')[-450:])
        if d.get('case')=='line':
            launch('line.py',HOME/'wavepy/python.exe')
            result=json.loads((folder/'line.json').read_text())
        else:
            launch('modes.py')
            result=json.loads((folder/'answer.json').read_text())
            if d.get('case')=='cavity':
                launch('resonator.py')
                result.update(json.loads((folder/'cavity.json').read_text()))
            elif d.get('case')=='guide':
                launch('wave.py',HOME/'wavepy/python.exe')
                result.update(json.loads((folder/'guide.json').read_text()))
        result['folder']=folder.name
        summary={k:v for k,v in result.items() if k not in ('points','triangles','msh')}
        with sqlite3.connect(root/'studies.sqlite') as db:
            db.execute('CREATE TABLE IF NOT EXISTS studies(id TEXT PRIMARY KEY,settings TEXT,results TEXT)')
            db.execute('INSERT INTO studies VALUES(?,?,?)',(folder.name,json.dumps({k:v for k,v in d.items() if k!='step'}),json.dumps(summary)))
        return result
    finally:busy.release()


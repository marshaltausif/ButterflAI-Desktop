"""Loopback-only workbench. Uses SciPy and NumPy for native mesh checks."""
import checks,quality
from engine import build,analyze,need
from pathlib import Path
import json,os,threading,subprocess,shutil,sys,tempfile,time,webbrowser,urllib.request,re
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
HOME=Path(__file__).resolve().parent
EXE=os.environ.get('OPENEMS_BIN') or (str(HOME.parent/'solver/openEMS/openEMS.exe') if (HOME.parent/'solver/openEMS/openEMS.exe').is_file() else shutil.which('openEMS')) or ('C:/openEMS/openEMS.exe' if os.name=='nt' else '')
if not Path(EXE).is_file():EXE=''
state={'stage':'idle'}
lock=threading.Lock()
cancel=threading.Event()
def active_time():
    # Solver budgets count awake time even across suspend and clock changes.
    if os.name=='nt':
        import ctypes
        t=ctypes.c_ulonglong()
        if ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(t)):return t.value*1e-7
    return time.monotonic()
def run(d,xml,info):
    try:
        import nativecheck
        need(info['cells']<=5000000,'Local run exceeds the five million node limit')
        report=nativecheck.inspect(d,xml,info,EXE)
        need(not report['errors'],' '.join(report['errors']))
        info['verification']={k:v for k,v in report.items() if k!='preview'}
        dest=HOME/'runs';dest.mkdir(exist_ok=True)
        folder=Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'),dir=dest))
        state['folder']=folder.name
        (folder/'model.xml').write_text(xml)
        (folder/'project.json').write_text(json.dumps(d,indent=2))
        (folder/'verification.json').write_text(json.dumps(info['verification'],indent=2))
        log=folder/'solver.log'
        with log.open('w') as fp:
            state['limit']=d['steps'];state['started']=time.time();started=active_time()
            threads=int(d.get('threads',2))
            need(1<=threads<=min(12,os.cpu_count() or 2),'Choose a valid local thread count.')
            info['threads']=threads
            proc=subprocess.Popen([EXE,'model.xml','--numThreads='+str(threads)],cwd=folder,stdout=fp,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            while proc.poll() is None:
                if active_time()-started>7200:
                    proc.terminate();proc.wait();raise ValueError('Local solve stopped after two hours. Refine the domain or step budget.')
                if cancel.wait(.3):
                    proc.terminate();proc.wait();state.update(stage='cancelled');return
                state['log']=log.read_text(errors='replace')[-1200:]
                if re.search(r'(?im)unused primitive[^\n]*property:\s*(?:drivem?|loadm?\d+|[iu]m?\d+)!?',state['log']):
                    proc.terminate();proc.wait()
                    raise ValueError('openEMS ignored a source, load or probe. Check port coordinates and grid alignment.')
                try:
                    with (folder/('u'+str(d.get('active',1)))).open('rb') as raw:
                        length=raw.seek(0,2)
                        raw.seek(max(0,length-10000))
                        lines=raw.read().decode('ascii',errors='ignore').splitlines()[1:-1]
                    values=[float(l.split()[1]) for l in lines if l and not l.startswith(('%','#')) and len(l.split())==2]
                    if values and all(abs(v)<1e60 for v in values):state['trace']=values[-220:]
                except (OSError,ValueError):pass
            state['log']=log.read_text(errors='replace')[-1700:]
            need(proc.returncode==0,'Solver failed. Review solver.log.')
        state['stage']='processing'
        need(not re.search(r'(?im)unused primitive[^\n]*property:\s*(?:drivem?|loadm?\d+|[iu]m?\d+)!?',log.read_text(errors='replace')),'Native drive or probe ignored. Check grid alignment.')
        rows=analyze(folder,d)
        lines=log.read_text(errors='replace').splitlines()
        warnings=[s for s in lines if any(k in s.lower() for k in ['warning','unused','error','abort'])]
        energy=[s.split('(')[-1].split('dB')[0].replace(' ','') for s in lines if 'Energy:' in s and 'dB' in s]
        if not quality.ended('\n'.join(lines)):warnings.append('Final logged energy does not confirm −50 dB decay. Check convergence and extend the run.')
        if max(sum(q[0]**2+q[1]**2 for q in row[3:]) for row in rows)>1.01:warnings.append('Power balance exceeds unity. Check port and grid before use.')
        if all(abs(row[2+d.get('active',1)][2])<.05 for row in rows):warnings.append('Near-total reflection across sweep. Inspect port contacts, wire discretization and shorts.')
        import hashlib
        version=re.search(r'openEMS[^\n]*version\s+(\S+)',log.read_text(errors='replace'),re.I)
        info['provenance']=dict(solver='openEMS',version=version[1] if version else 'unknown',geometrySHA256=hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest(),meshSHA256=hashlib.sha256((folder/'model.xml').read_bytes()).hexdigest(),frequencyUnit='GHz',lengthUnit='mm',impedanceUnit='ohm',revision=1)
        result=dict(rows=rows,info=info,warnings=warnings,project=d,folder=folder.name,quality=quality.assess(rows,d,'\n'.join(lines)))
        if d.get('fields'):
            try:
                import radiation
                result['radiation']=radiation.compute(folder,d,EXE)
            except Exception as e:warnings.append('Radiation processing failed: '+str(e))
        if result.get('radiation',{}).get('efficiency',0)>1.0:warnings.append('Field power exceeds accepted power. Refine before using gain.')
        result['evidence']=quality.evidence(result)
        temp=folder/'result.tmp'
        temp.write_text(json.dumps(result),encoding='utf8')
        temp.replace(folder/'result.json')
        checks.record(folder,'done')
        state.update(stage='done',result=result)
    except Exception as exc:state.update(stage='error',error=str(exc))
    finally:
        if 'folder' in locals() and not (folder/'result.json').exists():checks.record(folder,state.get('stage','error'))
def local_model(req):
    name=req['model'];need(re.fullmatch(r'[a-zA-Z0-9_.:/-]{1,100}',name) and 'cloud' not in name.lower(),'Enter the name of an installed local model')
    # No code execution. The response is an untrusted geometry draft.
    rules="""Return ONLY one JSON project, no code, no markdown. All coordinates in mm, frequency GHz. Project fields name, freq, span (fraction .1 to .85), z0 (ohms), res (integer 12 to 40), steps (12000), active (1 based port), objects. Each object has name, type, er (0 means PEC, >=1 dielectric), loss (tan delta, defaults 0). Allowed types: box has a,b opposite XYZ corners (metal sheets may have one zero dimension). cylinder has a,b XYZ endpoints and r radius. wire has r and pts array of XYZ vertices, PEC. polygon has pts array of XY pairs without repeated closing vertex, z base and h extrusion (0 for PEC sheet). port has a,b XYZ endpoints differing on ONE axis joining two conductors across an empty gap. Include at least one port. Maintain connectivity. Preserve unmentioned settings when editing. No expressions. Current project: """+json.dumps(req['project'])
    schema='json'
    if req.get('specOnly'):
        rules='Return only a JSON recipe. Choose zero-based index from '+json.dumps(req['families'])+'. Supply frequencyGHz, epsilon, thicknessMM, count and rows. Use 4.4, 1.6 mm, count 3 and rows 2 unless specified. Do not provide code.'
        limits={'index':(0,16),'frequencyGHz':(.01,300),'epsilon':(1,30),'thicknessMM':(.001,100),'count':(1,16),'rows':(1,16)}
        schema=dict(type='object',additionalProperties=False,properties={k:dict(type='integer' if k in ('index','count','rows') else 'number',minimum=a,maximum=b) for k,(a,b) in limits.items()},required=list(limits))
    payload=json.dumps(dict(model=name,stream=False,think=False,options=dict(temperature=0),format=schema,messages=[dict(role='system',content=rules),dict(role='user',content=str(req['prompt'])[:4000])])).encode()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    from providers import ensure_local
    ensure_local()
    with opener.open(urllib.request.Request('http://127.0.0.1:11434/api/chat',payload,{'Content-Type':'application/json'}),timeout=240) as r:
        obj=json.loads(json.load(r)['message']['content'])
    if req.get('specOnly'):
        need(isinstance(obj,dict) and set(obj)==set(limits),'Unexpected fields')
        units=re.findall(r'(?<![.\d])([0-9]+(?:\.[0-9]+)?)\s*(MHz|GHz)\b',str(req['prompt'])[:4000],re.I)
        if len(units)==1:
            value,unit=units[0]
            obj['frequencyGHz']=float(value)/(1000 if unit.lower()=='mhz' else 1)
        for k,(a,b) in limits.items():
            need(type(obj[k]) in (float,int) and a<=obj[k]<=b,'Invalid '+k)
            if k in ('index','count','rows'):need(type(obj[k]) is int,'Integer required')
    else:build(obj)
    return obj
ONLINE_ONLY=(HOME/'online.preview').exists()
class Service(BaseHTTPRequestHandler):
    def answer(self,obj,code=200):
        data=json.dumps(obj,allow_nan=False).encode() if not isinstance(obj,bytes) else obj
        self.send_response(code);self.send_header('Content-Type','application/json' if not isinstance(obj,bytes) else 'text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Frame-Options','DENY');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=self.server.host or self.path!='/':return self.answer({},404)
        self.answer((HOME/'ButterflAI.html').read_bytes())
    def do_POST(self):
        try:
            need(self.headers.get('Host')==self.server.host and self.headers.get('Origin')=='http://'+self.server.host and self.headers.get('Content-Type')=='application/json','Only local workbench requests allowed')
            size=int(self.headers.get('Content-Length',0));need(0<size<=2000000,'Request must be at most 2 MB')
            obj=json.loads(self.rfile.read(size))
            if ONLINE_ONLY:
                need(self.path not in ('/localModels','/ai','/researchDraft','/size'),'Research feature. Open the research edition to use this tool.')
                if self.path=='/designer':
                    need(not obj.get('paper'),'Paper reconstruction is experimental and disabled in the preview.')
                    need(obj.get('action') in ('block','requirements') or obj.get('provider') in ('chatgpt','api','groq','router'),'Online preview requires a supported hosted provider.')
            if self.path=='/native':
                from native_host import request
                mode=obj['mode']
                need(mode in ('cad','activate','build','assemble','studio','inspect','generated'),'Unknown native operation')
                project=obj.get('project')
                if mode=='generated':
                    import construction
                    construction.compile_model(project['construction'],{},step='native')
                if mode in ('build','assemble'):
                    need(len(project['objects'])<=64,'At most 64 parts per CAD assembly')
                    build(project,geometry_only=mode=="build")
                return self.answer(request(mode,project))
            if self.path=='/projects':
                import workspace_store
                return self.answer(workspace_store.handle(obj))
            if self.path=='/blueprint':
                import blueprint
                return self.answer(blueprint.design(obj))
            if self.path=='/localModels':
                import providers
                providers.ensure_local()
                return self.answer({'models':[x for x in providers.local_ready() or [] if 'cloud' not in x.lower()]})
            if self.path=='/providers':
                import providers
                return self.answer(providers.status(not ONLINE_ONLY))
            if self.path=='/lastDraft':
                import design_service
                return self.answer(design_service.latest())
            if self.path=='/agentStatus':
                import design_service
                return self.answer(dict(phase=design_service.status(obj.get('job'))))
            if self.path=='/designer':
                import design_service
                return self.answer(design_service.propose(obj))
            if self.path=='/network':
                import rf_network
                return self.answer(rf_network.analyze(obj))
            if self.path=='/freecad':
                import fc_bridge
                return self.answer(fc_bridge.command(obj))
            if self.path=='/identity':
                return self.answer({'product':'ButterflAI','version':'3.0','folder':str(HOME)})
            if self.path=='/showcase':
                key=obj.get('design')
                need(key in ['Wire-check','Splitwing-refined','Splitwing-original'],'Unknown study')
                return self.answer(json.loads((HOME/(key+'.json')).read_text()))
            if self.path=='/rank':
                import rank
                return self.answer(rank.search(HOME,obj))
            if self.path=='/experiment':
                import lab
                return self.answer(lab.execute(obj,EXE))
            if self.path=='/study':
                import sqlite3
                with sqlite3.connect(HOME/'runs'/'history.sqlite') as db:
                    row=db.execute('SELECT result FROM runs WHERE id=?',(obj['id'],)).fetchone()
                    need(row and row[0],'Run unavailable')
                    result=json.loads(row[0]);result['study']=quality.study(db,obj)
                    result['evidence']=quality.evidence(result)
                    db.execute('UPDATE runs SET result=? WHERE id=?',(json.dumps(result),obj['id']))
                run_id=obj['id']
                if re.fullmatch(r'[0-9]{8}-[0-9]{6}-[a-z0-9_]{8}',run_id):
                    path=HOME/'runs'/run_id/'result.json'
                    if path.is_file():
                        with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False,encoding='utf8') as tmp:json.dump(result,tmp)
                        Path(tmp.name).replace(path)
                return self.answer(result['study'])
            if self.path=='/solid':
                with tempfile.TemporaryDirectory() as td:
                    root=Path(td)
                    (root/'request.json').write_text(json.dumps(obj))
                    task=subprocess.run([sys.executable,'-X','utf8',str(HOME/'solid.py')],cwd=root,timeout=150,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    if task.returncode:raise ValueError(task.stderr.decode(errors='replace')[-400:])
                    return self.answer(json.loads((root/'part.json').read_text()))
            if self.path=='/history' and not (HOME/'runs'/'history.sqlite').exists():return self.answer([])
            if self.path in ['/history','/recall']:
                import sqlite3
                with sqlite3.connect(HOME/'runs'/'history.sqlite') as db:
                    if self.path=='/history':
                        return self.answer(db.execute("SELECT id,json_extract(project,'$.name'),CASE WHEN json_array_length(result,'$.warnings')>0 THEN 'review' ELSE 'done' END FROM runs WHERE result IS NOT NULL ORDER BY id DESC LIMIT 80").fetchall())
                    row=db.execute("SELECT result FROM runs WHERE id=?",(obj['id'],)).fetchone()
                    need(row and row[0],'Run unavailable')
                    return self.answer(json.loads(row[0]))
            if self.path=='/state':return self.answer(dict(state,available=bool(EXE)))
            if self.path=='/stop':cancel.set();return self.answer({})
            if self.path in ('/researchDraft','/literature'):
                import research
                return self.answer(research.literature(obj) if self.path=='/literature' else research.draft(obj))
            if self.path=='/ai':return self.answer(local_model(obj))
            if self.path=='/construction':
                import construction
                if obj.get('action')=='cadReview':
                    return self.answer(construction.compile_model(obj['model'],{},'review'))
                if obj.get('action') =='step':
                    project=obj['project']
                    construction.check(project)

                    return self.answer(construction.compile_model(project['construction'],project,True))
                return self.answer(construction.compile_model(obj['model'],obj['settings']))
            if self.path=='/size':
                if obj['project'].get('construction'):
                    import construction
                    return self.answer(construction.resize(obj))
                import sizing
                return self.answer(sizing.candidate(obj))
            if self.path=='/parameter':
                import parametric
                if obj['project'].get('construction'):
                    import construction
                    return self.answer(construction.resize(dict(project=obj['project'],factors={obj['key']:obj['factor']})))
                return self.answer(parametric.trial(obj))
            if self.path=='/dimensions':
                import dimensions
                return self.answer(dimensions.resolve(obj))
            if self.path=='/driven':
                import femstudy
                return self.answer(femstudy.execute(obj))
            xml,info=build(obj)
            if self.path=='/mesh':return self.answer(dict(info=info,xml=xml))
            need(self.path in ('/run','/verify') and EXE,'Install openEMS and restart ButterflAI')
            need(info['cells']<=5000000,'Local runner limit is 5M grid nodes. Reduce mesh or export XML.')
            with lock:
                need(state['stage'] not in ['running','processing'],'Solver busy')
                import nativecheck
                report=nativecheck.inspect(obj,xml,info,EXE)
                if self.path=='/verify':return self.answer(dict(info=info,report=report))
                need(not report['errors'],' '.join(report['errors']))
                info['verification']={k:v for k,v in report.items() if k!='preview'}
                cancel.clear();state.clear();state.update(stage='running',info=info)
                threading.Thread(target=run,args=(obj,xml,info),daemon=False).start()
            self.answer(info)
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):return
        except Exception as exc:self.answer(dict(error=str(exc)),400)
if __name__=='__main__':
    if '--no-browser' not in sys.argv:
        import start_windows
        start_windows.main()
        sys.exit()
    server=ThreadingHTTPServer(('127.0.0.1',0),Service)
    server.host='127.0.0.1:'+str(server.server_port)
    url='http://'+server.host+'/'
    print(url,flush=True)

    try:server.serve_forever()
    except KeyboardInterrupt:cancel.set()

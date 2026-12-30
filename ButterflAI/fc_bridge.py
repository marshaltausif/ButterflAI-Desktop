"""Local-only handoff. No request-supplied file paths, commands or Python."""
from pathlib import Path
import json,subprocess,sys,re,time,tempfile,math,base64
HOME=Path(__file__).resolve().parent
ROOT=HOME/'exchange'
def manifest(key):
 if not re.fullmatch(r'[0-9]{8}-[0-9]{6}-[a-f0-9]{8}',key):raise ValueError('Invalid snapshot ID')
 path=ROOT/key/'manifest.json'
 data=json.loads(path.read_text(encoding='utf8'))
 if data.get('key')!=key or not 1<=len(data['parts'])<=64:raise ValueError('Invalid assembly')
 return data
def command(obj):
 action=obj.get('action')
 if action=='open':
  from native_host import request
  return request('cad')
 if action=='list':
  return [manifest(f.parent.name) for f in sorted(ROOT.glob('*/manifest.json'),reverse=True)[:40]]
 if action!='convert':raise ValueError('Unknown CAD request')
 data=manifest(obj['key']);parts=[];stats=[]
 pitch=float(obj['pitch'])
 if not .001<=pitch<=1000:raise ValueError('Pitch must be 0.001–1000 mm')
 with tempfile.TemporaryDirectory() as folder:
  wd=Path(folder)
  for i,row in enumerate(data['parts']):
   label=str(row['name'])[:80]
   if row['type'] in ('polygon','box','wire','cylinder'):
    parts.append(dict(row,name=label));continue
   if row['type']=='port':
    parts.append(dict(type='port',name=label,er=0,a=row['a'],b=row['b'],**({'dcReturn':row['dcReturn']} if type(row.get('dcReturn')) is bool else {}),**({'symmetric':True} if row.get('symmetric') else {})))
    continue
   if row['type']=='mesh':
    from cadmesh import convert
    try:result=convert(ROOT/data['key']/(str(i)+'.mesh'),pitch,row)
    except ValueError as e:raise ValueError(f'{label} at {pitch:g} mm: {e}') from None
    delta=100*(result['stripVolume']/result['volume']-1)
    if abs(delta)>3:raise ValueError(f'{label}: area or volume changed by {delta:.2f}%. Reduce pitch and check thin features.')
    stats.append(dict(name=label,error=delta,count=len(result['objects'])))
    for part in result['objects']:
     part.update(name=label,er=row['er'],loss=row['loss'],sigma=row.get('sigma',0),cadSource=row['source'])
     parts.append(part)
    if len(parts)>1200:raise ValueError('Assembly too complex for the current strip budget.')
    continue
   file=ROOT/data['key']/(str(i)+'.step')
   if file.stat().st_size>16000000:raise ValueError('STEP exceeds 16 MB for '+label)
   req=dict(operations=[dict(shape='step')],pitch=pitch,step=base64.b64encode(file.read_bytes()).decode())
   (wd/'request.json').write_text(json.dumps(req))
   task=subprocess.run([sys.executable,'-X','utf8',str(HOME/'solid.py')],cwd=wd,timeout=150,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   if task.returncode:raise ValueError(label+' · '+task.stderr.decode(errors='replace')[-300:])
   out=json.loads((wd/'part.json').read_text())
   if not math.isclose(row['volume'],out['volume'],rel_tol=.0001):raise ValueError(label+' STEP volume mismatch')
   delta=100*(out['stripVolume']/out['volume']-1)
   if abs(delta)>3:raise ValueError(label+' volume drift above 3%. Reduce the CAD pitch.')
   stats.append(dict(name=label,error=delta,count=len(out['objects'])))
   for part in out['objects']:
    part.update(name=label,er=row['er'],loss=row['loss'],sigma=row.get('sigma',0),cadSource=row['source'])
    parts.append(part)
   if len(parts)>1200:raise ValueError('Too many solver strips. Increase pitch or simplify.')
 if len(parts)>1200:raise ValueError('Too many solver objects')
 return dict(objects=parts,stats=stats)


"""Local versioned project and recovery storage with atomic writes."""
import json,time,uuid,re,threading,os,math
from pathlib import Path
from engine import need
root=Path(__file__).resolve().parent/'projects'
lock=threading.RLock()
def check(d):
 need(isinstance(d,dict) and isinstance(d.get('name'),str) and len(d['name'])<=256,'A project needs a short name.')
 need(isinstance(d.get('objects'),list) and len(d['objects'])<=1200,'Invalid project size.')
 need(all(isinstance(o,dict) and o.get('type') in ('box','polygon','port','wire','cylinder') for o in d['objects']),'Unknown part type.')
 need(.01<=float(d['freq'])<=300,'Check center frequency.')
def handle(req):
 action=req.get('action')
 root.mkdir(exist_ok=True)
 with lock:
  if action=='sample':
   key=req.get('key');need(key in ('0','1','2'),'Unknown experiment')
   return json.loads((Path(__file__).resolve().parent/'qa4'/('run'+key+'.json')).read_text('utf8'))
  if action=='list':
   items=[]
   for f in sorted(root.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
    if not re.fullmatch('recovery|[0-9a-f]{32}',f.stem):continue
    try:
     d=json.loads(f.read_text(encoding='utf8'));check(d)
     items.append(dict(key=f.stem,name=d['name'],parts=len(d['objects']),ports=sum(o['type']=='port' for o in d['objects']),freq=d['freq'],time=f.stat().st_mtime))
    except (ValueError,KeyError,TypeError,OSError):continue
   return items
  if action=='read':
   key=req['key']
   need(re.fullmatch('recovery|[0-9a-f]{32}',key),'Invalid project key')
   d=json.loads((root/(key+'.json')).read_text(encoding='utf8'));check(d);return d
  need(action in ('save','backup'),'Invalid project command')
  d=req['project'];check(d)
  key='recovery' if action=='backup' else uuid.uuid4().hex
  text=json.dumps(d,ensure_ascii=False,allow_nan=False)
  need(len(text.encode('utf8'))<1900000,'Use Export for a project above 1.9 MB.')
  staging=root/(uuid.uuid4().hex+'.partial')
  staging.write_text(text,encoding='utf8');staging.replace(root/(key+'.json'))
  return dict(key=key)


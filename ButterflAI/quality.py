"""Acceptance checks from stored solver evidence, independent of client labels."""
import json,math,re
from engine import need
def ended(log):
 if re.search(r'(?i)before the end-criteria|maximum number of timesteps.*reached|aborted',log):return False
 matches=re.findall(r'(?i)end-criteria of\s*(-?\s*\d+(?:\.\d+)?)\s*dB reached after',log)
 return bool(matches and float(matches[-1].replace(' ',''))<=-50)
def study(db,request):
 ids=[r['id'] for r in request['study']['rows']]
 need(1<=len(ids)<=6 and len(set(ids))==len(ids) and ids[-1]==request['id'],'Invalid study history')
 rows=[];issues=[];prior=None;meshes=set();topology=None
 tol=float(request['study'].get('deltaS',.02))
 need(0<tol<=.02,'Invalid wave tolerance')
 for id in ids:
  data=db.execute("SELECT result,log FROM runs WHERE id=? AND status='done'",(id,)).fetchone()
  need(data and data[0],'Missing completed solver pass')
  run=json.loads(data[0]);d=run['project'];level=d.pop('res');active=d['active']+2
  vf=run['info'].get('verification',{})
  mesh=run['info'].get('provenance',{}).get('meshSHA256')
  if not mesh:issues.append('Mesh fingerprint unavailable')
  elif mesh in meshes:issues.append('Repeated mesh cannot establish refinement')
  meshes.add(mesh)
  # Group IDs can be renumbered. Compare the actual terminal equivalence classes.
  ids_seen={}
  contacts=tuple(tuple(ids_seen.setdefault(v,len(ids_seen)+1) if v else 0 for v in f['components']) for f in vf.get('feeds',[]))
  current=(vf.get('components'),contacts)
  if not contacts or any(not v for pair in contacts for v in pair):issues.append('Terminal connectivity unverified')
  if prior is None:design=d;topology=current
  elif current!=topology:issues.append('Conductor or terminal topology changed')
  if rows and (run['info'].get('cells') or 0)<=(rows[-1]['nodes'] or 0):issues.append('Grid node count did not increase')
  need(d==design and (not rows or rows[-1]['res']<level),'The geometry, feed or sweep changed between passes, or resolution did not rise.')
  a=run['rows'];need(len(a)==101,'Incomplete frequency sweep')
  if prior is not None:
   need(all(i[0]==j[0] and len(i)==len(j) for i,j in zip(a,prior)),'Frequency or port data changed')
  delta=max(abs(complex(*p[:2])-complex(*q[:2])) for i,j in zip(a,prior) for p,q in zip(i[3:],j[3:])) if prior else None
  drift=max(abs(i[active][2]-j[active][2]) for i,j in zip(a,prior)) if prior else None
  if prior is not None and id==ids[-1] and drift>=1:issues.append('Reflection changed ≥1 dB across the band')
  k=min(range(101),key=lambda i:a[i][active][2])
  center=a[50][active][2]
  if not ended(data[1] or ''):issues.append('Time decay unconfirmed')
  if not run.get('info',{}).get('verification',{}).get('hash'):issues.append('Missing native verification')
  if run.get('warnings') or run['info'].get('verification',{}).get('errors'):issues.append('Solver warnings or verification errors')
  if run['info'].get('verification',{}).get('warnings'):issues.append('Review native mesh warnings')
  if any('stripline' in w or 'stub' in w or 'Diameter below' in w for w in run['info'].get('warnings',[])):issues.append('Unresolved feed or thin feature')
  if any('unverified' in w.lower() for w in run['info'].get('verification',{}).get('warnings',[])):issues.append('Unverified feed contact')
  if k in (0,100):issues.append('Band-edge minimum')
  if not all(math.isfinite(v) for r in a for wave in r[3:] for v in wave):raise ValueError('Invalid response')
  rows.append(dict(id=id,res=level,f=a[k][0],db=a[k][active][2],center=center,delta=delta,drift=drift,decayed=ended(data[1] or ''),nodes=run['info'].get('cells'),worst=max(v[active][2] for v in a)))
  prior=a
 if len(rows)<3:issues.append('At least three grids required')
 if len(rows)>1:
  p,q=rows[-2:]
  if abs(p['f']/q['f']-1)>=.005:issues.append('Minimum frequency shifted ≥0.5%')
  if abs(p['db']-q['db'])>=.5:issues.append('Minimum changed ≥0.5 dB')
  if abs(p['center']-q['center'])>=.5:issues.append('Center changed ≥0.5 dB')
  if q['delta']>=tol:issues.append('Complex S change exceeds tolerance')
 return dict(rows=rows,deltaS=tol,verified=True,stable=not issues,note='Stable driven column across final two grids' if not issues else 'Unresolved · '+' · '.join(dict.fromkeys(issues)))
def assess(rows,d,log):
 k=d['active']+2
 low=min(range(len(rows)),key=lambda i:rows[i][k][2])
 from rfcheck import performance
 return dict(band=performance(rows,d),decayed=ended(log),edge=low in (0,len(rows)-1),center=rows[50][k][2],best=rows[low][k][2],freq=rows[low][0])

def evidence(r):
 # A convergence result is numerical evidence only, never permission to promote a full design.
 info=r['info'];vf=info.get('verification',{});q=r.get('quality',{})
 band=q.get('band',{})
 health=q.get('decayed') and not r.get('warnings')
 study=r.get('study',{})
 stable=study.get('verified') and study.get('stable') and health and not vf.get('errors') and bool(vf.get('hash'))
 return dict(status='Converged' if stable else 'Simulated',checks={
 'setup':'failed' if vf.get('errors') else ('review' if vf.get('warnings') or info.get('warnings') else 'checked' if vf.get('hash') else 'unknown'),
 'feed':'isolated line required','mesh':'stable' if stable else 'unconfirmed','solver':'decayed' if health else 'review',
 'band':'met at samples' if band.get('passBand') else 'missed' if band else 'unknown',
 'crossCheck':'unconfirmed','measurement':'unconfirmed'},qualified=False)

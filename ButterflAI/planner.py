from pathlib import Path
import urllib.request as u,json,time,sys
def ask(folder,stage,brief,instructions,schema='json',limit=750):
 folder=Path(folder);folder.mkdir(exist_ok=True,parents=True)
 payload=dict(model='qwen3:4b',stream=True,think=False,options=dict(temperature=0,num_predict=limit,num_ctx=4096),format=schema,messages=[dict(role='system',content=instructions),dict(role='user',content=brief)])
 (folder/(stage+'-input.json')).write_text(json.dumps(payload,indent=2))
 print(stage,'running',flush=True)
 with u.build_opener(u.ProxyHandler({})).open(u.Request('http://127.0.0.1:11434/api/chat',json.dumps(payload).encode(),{'Content-Type':'application/json'}),timeout=700) as f:
  lines=[json.loads(line) for line in f]
  r=lines[-1];r['message']['content']=''.join(x['message']['content'] for x in lines)
 (folder/(stage+'-raw.json')).write_text(json.dumps(r,indent=2))
 print(stage,r.get('done_reason'),r.get('eval_count'),flush=True)
 return json.loads(r['message']['content'])
if __name__=='__main__':
 print(ask('trial','plan',sys.argv[1],'You are the RF designer. Return JSON only. Propose a physically realizable CAD construction strategy, including coordinate system, each separate conductor and dielectric layer, feed and return current paths, polarization arrangement, assumed materials and dimensions in mm, tuning bounds and independent validation requirements. No code, no simulation claims. Under 450 tokens.',limit=680))


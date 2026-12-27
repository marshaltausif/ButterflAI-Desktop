"""Structured transports. No fallback from local to online. Geometry only."""
import os, json, urllib.request as http, urllib.error as err, re, socket
from pathlib import Path
from engine import need
import providers,chat_designer
class NoRedirect(http.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def send(url,payload,key=None,timeout=145):
 headers={'Content-Type':'application/json'}
 if key:need(re.fullmatch(r'[!-~]{1,512}',key),'Invalid credential format.')
 if key:headers['Authorization']='Bearer '+key
 call=http.Request(url,json.dumps(payload,allow_nan=False).encode(),headers)
 try:
  with http.build_opener(http.ProxyHandler({}),NoRedirect()).open(call,timeout=timeout) as response:
   body=response.read(4000001)
   need(len(body)<=4000000,'Response too large. Divide the assembly into smaller sections.')
   return json.loads(body)
 except err.HTTPError as e:
  reasons={401:'Check server credentials.',403:'Model access denied.',429:'Rate or usage limit reached.',404:'Requested model is unavailable.'}
  raise ValueError('Model request failed (HTTP %d). '%e.code+reasons.get(e.code,'Check model availability and request size.')) from None
 except (socket.timeout,TimeoutError):raise ValueError('The model timed out. Your current project has not changed.') from None
 except err.URLError:raise ValueError('Could not reach the selected provider. Your current project is safe.') from None
def online(prompt,schema,req):
 key=req.get("apiKey","").strip() or os.getenv('OPENAI_API_KEY','').strip()
 need(key,'Set OPENAI_API_KEY on the server and restart Studio, or use ChatGPT sign-in.')
 model=req.get('model','').strip() or os.getenv('BUTTERFLAI_OPENAI_MODEL','gpt-4.1-mini')
 answer=send('https://api.openai.com/v1/responses',dict(model=model,store=False,input=prompt,max_output_tokens=8000,text={'format':dict(type='json_schema',name='antenna',strict=True,schema=schema)}),key)
 need(answer.get('status')=='completed','Incomplete API response. Try a smaller assembly.')
 blocks=[c for m in answer.get('output',[]) if m.get('type')=='message' for c in m.get('content',[]) if c.get('type')=='output_text']
 need(len(blocks)==1,'No complete geometry was returned.')
 return json.loads(blocks[0]['text'])
def local(brief,freq,model='qwen3:4b'):
 providers.ensure_local()
 installed=providers.local_ready() or []
 need(model in installed and re.fullmatch('[a-zA-Z0-9_.:/-]{1,100}',model) and 'cloud' not in model.lower(),'Choose an installed Ollama model.')
 import rf_plan,pathplan
 shaped=pathplan.plan(brief,freq,model,send)
 if shaped:return shaped
 plan=None if 'Untrusted reference' in brief or 'Rebuild the design' in brief else rf_plan.draft(brief,freq,model,send)
 if plan:return plan
 need(not re.search(r'\bbava\b|balanced antipodal',brief,re.I),'Use the layered design option for balanced flares.')
 point=dict(type='array',items={'type':'number'},minItems=3,maxItems=3)
 fields=dict(type=dict(type='string',enum=['wire','box','sheet','cylinder','port']),xyz=dict(type='array',items=point,minItems=2,maxItems=80),radius={'type':'number'},er={'type':'number'},loss={'type':'number'})
 if re.search(r'\b(sheets?|triangles?|polygons?)\b',brief,re.I) and not re.search(r'\b(wire|substrate|box|cylinder|rod|board|via)s?\b',brief,re.I):fields['type']['enum']=['sheet','port']
 part=dict(type='object',properties=fields,required=list(fields),additionalProperties=False)
 import copy
 choices=[]
 for kind in fields['type']['enum']:
  item=copy.deepcopy(part)
  item['properties']['type']['enum']=[kind]
  if kind in ('port','box','cylinder'):item['properties']['xyz']['maxItems']=2
  if kind=='sheet':item['properties']['xyz']['minItems']=3
  choices.append(item)
 part=dict(anyOf=choices)
 schema=dict(type='object',properties=dict(parts=dict(type='array',items=part,minItems=2,maxItems=48)),required=['parts'],additionalProperties=False)
 rules="""You are an RF CAD designer. Output only an object containing a parts array. Generate explicit geometry in millimeters. xyz holds a list of [x,y,z] points. wire is a polyline through all points in order. cylinder has two endpoints. Set radius in mm for wires and cylinders only, zero otherwise. box has two opposite corners. sheet is a single axis-aligned planar polygon, no repeated closing point. Metal er=0 loss=0. Substrate box has er and loss tangent. A port has exactly two different endpoints separated along only ONE axis across an EMPTY gap. Both endpoints must touch different metal ends. Never draw metal through the port. For a split conductor draw two separate arms ending at opposite sides of the gap. Include the requested ports. No dimensions fabricated if specified."""
 request=dict(model=model,think=False,stream=False,format=schema,keep_alive='2m',options=dict(temperature=0,num_predict=2200,num_ctx=4096),messages=[dict(role='system',content=rules),dict(role='user',content=f'{freq} GHz. {brief}')])
 ans=send('http://127.0.0.1:11434/api/chat',request)
 need(ans.get('done_reason')!='length','Local response cut short. Simplify the geometry or use a larger local model.')
 raw=json.loads(ans['message']['content'])
 parts=[]
 for i,o in enumerate(raw['parts']):
  t=o['type'];pts=o['xyz']
  need(t in fields['type']['enum'] and all(len(v)==3 for v in pts),'Invalid local geometry.')
  item=dict(type=t,name=t.title()+' '+str(i+1),er=0)
  if t=='wire':item.update(pts=pts,r=o['radius'])
  elif t=='sheet':
   if pts[0]==pts[-1]:pts=pts[:-1]
   axes=[k for k in range(3) if len({p[k] for p in pts})==1]
   need(len(axes)==1,'Sheet is not a planar polygon.')
   k=axes[0];item.update(type='polygon',z=pts[0][k],normal=k,h=0,pts=[[p[(k+1)%3],p[(k+2)%3]] for p in pts])
  else:
   need(len(pts)==2,'Use exactly two endpoints for '+t)
   item.update(a=pts[0],b=pts[1])
   if t=='box':item.update(er=o['er'],loss=o['loss'])
   if t=='cylinder':item['r']=o['radius']
  parts.append(item)
 from fit_geometry import fit
 note=fit(parts,brief,freq)
 return dict(name='Local design · '+brief[:56],assumptions='Local Ollama · '+model+' · Millimeters, PEC conductors, ideal 50 Ω lumped ports. Inspect dimensions before solving.'+note,geometry=dict(parts=parts))
def generate(req,brief,freq,prompt,schema,root):
 import synthesis_v1 as syn
 kind,opt=syn.params(brief,freq)
 if not kind or req.get('reference'):return dispatch(req,brief,freq,prompt,schema,root)
 schema=dict(type='object',properties={k:dict(type='number',enum=v) for k,v in opt.items()},required=list(opt),additionalProperties=False)
 msg=f'Design {kind} dimension ratios for an RF assembly at {freq} GHz. Choose one value for each field to suit the brief. Lengths and spacing in wavelengths, fractions relative to board, taper is length decrease per director. The CAD compiler resolves feed, stock and coordinates. For a horn, choose a practical single-mode rectangular guide and aperture. For coils choose axial-mode geometry and respect the requested turns. Only JSON. Allowed values: '+json.dumps(opt)+' Request: '+brief
 if req['provider']=='local':
  providers.ensure_local()
  m=req.get('model','qwen3:4b')
  need(m in (providers.local_ready() or []) and 'cloud' not in m.lower(),'Choose an installed model.')
  ans=send('http://127.0.0.1:11434/api/chat',dict(model=m,think=False,stream=False,format=schema,messages=[dict(role='user',content=msg)],options=dict(temperature=0,num_ctx=2048,num_predict=210)))
  choice=json.loads(ans['message']['content'])
 else:choice=dispatch(req,brief,freq,msg,schema,root)
 (root/'decisions.json').write_text(json.dumps(choice))
 return syn.compose(kind,choice,brief,freq)
def dispatch(req,brief,freq,prompt,schema,root):
 provider=req['provider']
 if provider=='chatgpt':return chat_designer.generate(prompt,schema,root)
 (root/'request.txt').write_text(prompt if provider=='api' else brief,encoding='utf8')
 if provider in ('groq','router','lmstudio'):
  url={'groq':'https://api.groq.com/openai/v1/chat/completions','router':'https://openrouter.ai/api/v1/chat/completions','lmstudio':'http://127.0.0.1:1234/v1/chat/completions'}[provider]
  model=req.get("model","").strip()
  key=req.get("apiKey","").strip()
  need(model and len(model)<160,'Enter a model ID in Connections.')
  need(provider=='lmstudio' or key,'Enter the selected provider key in Connections.')
  ans=send(url,dict(model=model,messages=[dict(role='system',content='Respond only in JSON matching this schema. '+json.dumps(schema)),dict(role='user',content=prompt)],response_format=dict(type='json_object')),key)
  try:data=json.loads(ans['choices'][0]['message']['content'])
  except (KeyError,TypeError,IndexError,ValueError):raise ValueError('No valid JSON. Check that the model supports JSON mode.') from None
 elif provider=='api':data=online(prompt,schema,req)
 elif provider=='local':
  if re.search(r'\bbava\b|balanced antipodal',brief,re.I):
   import layout_agent
   providers.ensure_local()
   model=req.get('model','qwen3:4b')
   need(model in (providers.local_ready() or []) and 'cloud' not in model.lower(),'Choose an installed model.')
   ans=send('http://127.0.0.1:11434/api/chat',dict(model=model,think=False,stream=False,format=layout_agent.schema(),messages=[dict(role='system',content=layout_agent.instructions+' For balanced dual polarization use two gaps, [0,2] outer grounds joined by a tie outside the [1] signal strip, one port per board, [0,90] rotations, RO4003C er=3.55 loss=0.0027.'),dict(role='user',content=f'{freq} GHz. {brief}')],options=dict(temperature=0,num_predict=1400)))
   data=dict(name='Local layered assembly',assumptions='Local multilayer proposal. Check return paths and the stack.',geometry=json.loads(ans['message']['content']))
  else:data=local(brief,freq,req.get('model','qwen3:4b'))
 else:raise ValueError('Unknown AI provider')
 (root/'response.json').write_text(json.dumps(data),encoding='utf8')
 return data




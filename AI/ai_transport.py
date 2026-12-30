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
def generate(req,brief,freq,prompt,schema,root):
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
  providers.ensure_local()
  model=req.get('model') or 'qwen3:4b'
  need(model in (providers.local_ready() or []) and 'cloud' not in model.lower(),'Choose an installed local Ollama model.')
  ans=send('http://127.0.0.1:11434/api/chat',dict(model=model,think=False,stream=False,format=schema,keep_alive='3m',messages=[dict(role='system',content=prompt),dict(role='user',content=f'{freq:g} GHz. '+brief)],options=dict(temperature=0,num_ctx=6144,num_predict=2000)),timeout=480)
  need(ans.get('done_reason')!='length','Local response cut short. Simplify the geometry or use a larger local model.')
  data=json.loads(ans['message']['content'])
 else:raise ValueError('Unknown AI provider')
 (root/'response.json').write_text(json.dumps(data),encoding='utf8')
 return data

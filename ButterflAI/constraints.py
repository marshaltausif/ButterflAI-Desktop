import math,re
def check(p,brief,freq):
 L,W,h,g=p['length'],p['width'],p['layerMM'],p['gaps']
 lam=299.792458/freq
 issues=[]
 def need(x,msg):
  if not x:issues.append(msg)
 need(.4*lam<L<=2*lam and .25*lam<W<=1.3*lam,f'Local grid budget: wavelength {lam:.2f} mm. Use length 0.5 to 2 wavelengths and width 0.3 to 1 wavelength.')
 need(1<=g<=6 and .05<=h<=lam/5 and 0<p['lead']<L/2 and 0<p['rate']<=10,'Require 1–6 dielectric gaps, finite positive thickness, lead less than half length, rate in (0,10].')
 need(1<=p['er']<=30 and 0<=p['loss']<1,'Invalid material')
 if '4003' in brief:need(p['er']==3.55 and p['loss']==.0027,'Stock material must use er=3.55 and loss=0.0027.')
 layers={}
 for a in p['ribbons']:
  need(all(0<=k<=g for k in a['planes']),'Plane index outside stack')
  need(all(-W/2<=x<=W/2 for x in a['low']+a['high']),'Sheet edges outside centered board. Use -width/2 to +width/2.')
  need(all(y-x>=.25 for x,y in zip(a['low'],a['high'])),'Zero or narrow strip. low[0] < high[0] and low[1] < high[1], separation >= 0.25 mm.')
  for k in a['planes']:layers.setdefault(k,[]).append(a)
 for kind in ('ports','ties'):
  for a,b,y in p[kind]:
   need(a!=b and a==int(a) and b==int(b),'Distinct integer terminal planes required')
   for z in (a,b):
    need(any(r['low'][0]<y<r['high'][0] for r in layers.get(z,[])),f'{kind} must touch metal inside both launch strips at y={y}.')
   for z in layers:
    if min(a,b)<z<max(a,b):need(not any(r['low'][0]<=y<=r['high'][0] for r in layers[z]),'Tie or port passes through intermediate metal. Place tie outside signal trace.')
 need(len(p['ports'])>0 and all(abs(a[2]-b[2])>.15 for a in p['ports'] for b in p['ties']),'Feed and tie must be separate. Tie grounds only, never connect input to ground.')
 need(all(k in (0,90,180,270) for k in p['rotations']),'Choose cardinal rotations only.')
 if re.search('dual.pol',brief,re.I):
  need(len(p['rotations'])*len(p['ports'])==2 and len({k%180 for k in p['rotations']})==2,'Need two orthogonal instances (0 and 90 degrees), one port per instance.')
 if re.search('balanced antipodal|BAVA',brief,re.I):
  need(g==2 and set(layers)=={0,1,2},'Three conductors on planes 0,1,2 require two dielectric gaps.')
  need(any(set(a['planes'])=={0,2} for a in p['ribbons']) and any(a['planes']==[1] for a in p['ribbons']),'Two matching exterior grounds and one central signal required.')
  need(any({a,b}=={0,2} for a,b,y in p['ties']),'Both exterior grounds need a common return path clear of the signal.')
  need(all(1 in (a,b) for a,b,y in p['ports']),'Port must drive signal against one ground.')
  need(p['rate']>=1 and len(layers.get(1,[]))==1 and len(layers.get(0,[]))==1 and any(a['high'][1]<0 for a in p['ribbons']) and any(a['low'][1]>0 for a in p['ribbons']),'Use nontrivial exponential rate. Separate aperture ends on opposite sides of Y=0. The input traces overlap at y=0.')
 return list(dict.fromkeys(issues))


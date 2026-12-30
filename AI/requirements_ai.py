"""Translate explicit clauses into pre-mesh, repeatable measurements. No antenna dispatch."""
import math,re,json
from engine import need,num
import checks,rfcheck

WORDS=['zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve']
COUNT=r'(single|[0-9]+|'+'|'.join(WORDS)+')'
VALUE=r'(\d*\.?\d+)'
def count(x):
    return int(x) if x.isdigit() else 1 if x=='single' else WORDS.index(x)
def parse(brief):
    s=brief.lower().replace('−','-').replace('–','-')
    rules=[]
    def add(k,x):
        prev=[r for r in rules if r['key']==k]
        need(not prev or prev[0]['value']==x,'Conflicting '+k+' requirements. State a single target.')
        if not prev:rules.append(dict(key=k,value=x))
    words=r'(?:independent|separate|straight|solid|round|cylindrical|circular|lumped|metal|pec|copper|identical|flat|rectangular|parallel|orthogonal|grounded|continuous|conducting)'
    for m in re.finditer(r'(?<![\d.])\b'+COUNT+r'[\s-]+(?:'+words+r'\s+)*(cylinders?|rods?|wires?|ports?|feeds?|holes?|slots?|vias?|slabs?)\b',s):
        k=m[2].rstrip('s')
        if k=='feed' and re.match(r'\s+(?:gap|line|width|point|offset)',s[m.end():]):continue
        if k=='wire' and re.match(r'\s+arms?',s[m.end():]) and 'floating' in s:continue
        if k=='hole' and 'each' in s[m.end():m.end()+45]:continue
        add({'feed':'port','rod':'cylinder','via':'via'}.get(k,k),count(m[1]))
    if re.search(r'\b(?:cylindrical rods?|solid cylinders?|solid rods?)\b',s):
        add('solid rods',True)
        if re.search(r'\b(?:orthogonal|two|2)\s+pairs?\s+of\s+(?:straight |solid |metal |cylindrical )*(?:rods|cylinders)',s):add('cylinder',4)
    if re.search(r'\borthogonal\s+(?:square |rectangular |wire |circular )*loops?\b',s):add('orthogonal loops',True)
    elif re.search(r'\borthogonal\b',s):add('orthogonal',True)
    for m in re.finditer(r'\b'+COUNT+r'\s+(?:(?:independent|orthogonal|ideal|vertical|horizontal|lumped|gap)\s+|\d+(?:\.\d+)?\s*[- ]?(?:ohms?|ω)\s+)*ports?\b',s):add('port',count(m[1]))
    if re.search(r'\b(?:no ports?|portless|geometry only|without (?:a )?(?:feed|ports?))\b',s):add('port',0)
    if re.search(r'\b(?:waveguide|coaxial|modal|floquet|wave)[ -]+(?:mode[ -]+)?ports?\b',s):add('unsupported modal port',True)
    if re.search(r'\b(?:single|double|dual)?\s*(?:balanced antipodal|bava)\b',s):add('balanced stack',True)
    if re.search(r'\b(?:free space|in air|no substrate)\b',s) and not re.search('dielectric|on a substrate',s):add('air only',True)
    if re.search(r'\b(?:microstrip (?:feed|line)|feed[ -]?line|stripline)\b',s):
        add('feed line','stripline' if 'stripline' in s else 'microstrip')
    for m in re.finditer(VALUE+r'\s*mm\s+(?:(?:center|central|centered|feed|port)\s+)*gaps?\b|\bgaps?\s*(?:of|is|=|:)?\s*'+VALUE+r'\s*mm\b',s):
        add('gap mm',float(m[1] or m[2]))
    for k,pattern in [('radius mm',r'\bradius\s*(?:of|=|is)?\s*'+VALUE+r'\s*mm'),('impedance ohm',VALUE+r'\s*[- ]?(?:ohms?\b|ω)'),('permittivity',r'\b(?:er|permittivity|epsilon_r)\s*(?:of|=|is)?\s*'+VALUE),('loss tangent',r'\b(?:loss tangent|tan delta)\s*(?:of|=|is)?\s*'+VALUE)]:
        for m in re.finditer(pattern,s):
            if k=='radius mm' and re.search(r'\b(?:winding|turn|helix|coil|loop|bend|inner|outer|arc|curvature|disc|disk|ground|fillet)\s+$',s[:m.start()]):
                if re.search(r'\b(?:winding|turn|helix|coil)\s+$',s[:m.start()]):add('winding radius mm',float(m[1]))
                continue
            add(k,float(m[1]))
    m=re.search(r'(?:feed|port|gap)\s+(?:gap\s+)?(?:along|on|parallel to)\s+(?:the\s+)?([xyz])\b',s)
    if m:add('axis',m[1].upper())
    if re.search(r'(?:gaps?|feeds?|ports?).{0,45}centered at',s):
        xyz=re.findall(r'\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)',s)
        if xyz:add('centers mm',[list(map(float,x)) for x in xyz])
    if re.search(r'\b(?:hole|opening|cutout)\b.{0,40}\beach (?:plate|sheet|arm)\b',s):add('hole per plate',True)
    if re.search(r'\bsquare (?:hole|opening|cutout)',s):add('square holes',True)
    if re.search(r'floating (?:\w+ )?wire\b',s):add('floating wire',True)
    if re.search(r'\bbent wires?\b',s):add('bent wire',True)
    return rules

def values(rules):return {r['key']:r['value'] for r in rules}
def restrict(schema,rules,local):
    want=values(rules)
    prop=schema['properties']
    if local and 'port' in want:
        n=want['port'];need(n<=8,'Planner supports at most eight ports.')
        prop['ports'].update(minItems=n,maxItems=n)
    shapes=prop['parts' if local else 'operations']['items']['properties']['tool']
    if (want.get('cylinder') or want.get('solid rods')) and not (want.get('wire') or want.get('floating wire') or want.get('bent wire')):
        shapes['enum']=[x for x in shapes['enum'] if x not in ('straightWire','bentWire','absolutePolyline','wire')]
    if want.get('air only'):shapes['enum']=[x for x in shapes['enum'] if x!='slab']
    if want.get('unsupported modal port'):raise ValueError('Requested modal excitation is unavailable. A lumped feed cannot replace it.')
    if want.get('balanced stack'):raise ValueError('Balanced stack generation is experimental. Define the transition, return connections and line cross-section manually before verification.')
    return schema

def validate(d,rules):
    want=values(rules);objects=d['objects']
    ports=[o for o in objects if o['type']=='port']
    rods=[o for o in objects if o['type']=='cylinder']
    wires=[o for o in objects if o['type']=='wire']
    dielectrics=[o for o in objects if o.get('er')]
    traces=[]
    def eq(k,got,unit=''):
        if k not in want:return
        target=want[k]
        test=math.isclose(got,target,abs_tol=1e-6) if type(target) in (int,float) else got==target
        need(test,f'{k}: measured {got}{unit}, required {target}{unit}.')
        traces.append(dict(check=k,actual=got,required=target))
    eq('cylinder',len(rods));eq('wire',len(wires));eq('port',len(ports))
    eq('slab',len([o for o in dielectrics if o['type']=='box']))
    eq('impedance ohm',d['z0'])
    if 'solid rods' in want:need(rods,'Expected solid cylinders. Wire paths do not satisfy this requirement.')
    if 'air only' in want:need(not dielectrics,'Unexpected dielectric in a free-space drawing.')
    if 'unsupported modal port' in want or 'balanced stack' in want:raise ValueError('This feed needs an independently qualified launch.')
    if 'bent wire' in want:need(any(len(w['pts'])>2 for w in wires),'Missing requested wire bend.')
    for k,field in [('permittivity','er'),('loss tangent','loss')]:
        if k in want:need(any(math.isclose(o.get(field,0),want[k],abs_tol=1e-7) for o in dielectrics),f'No dielectric with {k} {want[k]}.')
    if 'radius mm' in want:
        need(rods or wires,'No round objects found for the specified radius.')
        for o in rods+wires:eq('radius mm',o['r'])
    if 'winding radius mm' in want:
        helices=[w for w in wires if len(w['pts'])>=8 and len(set(round(p[2],7) for p in w['pts']))>=4]
        need(helices,'Provide an axial curve to check winding radius.')
        for w in helices:
            pts=w['pts'];a=pts[0]
            b=max(pts,key=lambda p:math.dist(a[:2],p[:2]))
            u,v=b[0]-a[0],b[1]-a[1]
            c=max(pts,key=lambda p:abs(u*(p[1]-a[1])-v*(p[0]-a[0])))
            x,y=c[0]-a[0],c[1]-a[1];det=2*(u*y-v*x)
            need(abs(det)>1e-10,'Cannot measure winding radius.')
            cx=a[0]+((u*u+v*v)*y-(x*x+y*y)*v)/det
            cy=a[1]+((x*x+y*y)*u-(u*u+v*v)*x)/det
            radii=[math.hypot(p[0]-cx,p[1]-cy) for p in pts]
            need(max(radii)-min(radii)<1e-5,'Winding is not circular about Z.')
            eq('winding radius mm',sum(radii)/len(radii))
    axes=[];centers=[]
    for p in ports:
        a,b=p['a'],p['b'];axis=[i for i in range(3) if a[i]!=b[i]]
        need(len(axis)==1,'Feed endpoints must differ on exactly one axis.')
        k=axis[0];axes.append(k);centers.append([(u+v)/2 for u,v in zip(a,b)])
        eq('gap mm',math.dist(a,b))
        if len(ports)==1:eq('axis','XYZ'[k])
    if 'gap mm' in want or 'axis' in want:need(ports,'Missing feed for requested gap or axis.')
    if 'centers mm' in want:
        need(len(centers)==len(want['centers mm']) and all(math.dist(a,b)<1e-6 for a,b in zip(sorted(centers),sorted(want['centers mm']))),f"Port centers {centers} differ from required {want['centers mm']}.")
    if 'orthogonal loops' in want:
        planes=[]
        for w in wires:
            flat=[i for i in range(3) if max(p[i] for p in w['pts'])-min(p[i] for p in w['pts'])<1e-6]
            if len(flat)==1:planes.append(flat[0])
        need(len(set(planes))>=2,'Expected wire loops in perpendicular planes.')
    if 'orthogonal' in want:
        need(len(axes)>=2 and len(set(axes))==len(axes),'Require distinct orthogonal feed axes.')
        if want.get('cylinder')==2*len(ports):
            used=set()
            for port,k in zip(ports,axes):
                for t,side in [('a',-1),('b',1)]:
                    pt=port[t]
                    candidates=[i for i,r in enumerate(rods) if i not in used and
                        any(math.dist(pt,r[u])<1e-6 and all(abs(pt[j]-r[v][j])<1e-6 for j in range(3) if j!=k)
                        and (r[v][k]-pt[k])*(port['b'][k]-port['a'][k])*side>0 for u,v in [('a','b'),('b','a')])]
                    need(candidates,f'No separate outward solid rod at terminal {pt}.')
                    used.add(candidates[0])
    if 'floating wire' in want:
        need(any(not any(checks.touches(w,p[k]) for p in ports for k in ('a','b')) for w in wires),'Missing floating wire.')
    if 'hole' in want or 'hole per plate' in want or 'square holes' in want:
        holes=[s.get('holes',0) for s in d.get('cadStats',[])]
        need(sum(holes)>0,'No through-hole measured in the CAD sheets.')
        eq('hole',sum(holes))
        if 'hole per plate' in want:need(len(holes)>=2 and all(h==1 for h in holes),'Expected a single through-hole in each plate.')
        if 'square holes' in want:
            import dimensions
            m=d['construction'];ops=m['operations'];byid={o['id']:o for o in ops}
            cutters=[byid[o['refs'][1]] for o in ops if o['tool']=='cut']
            need(cutters and all(o['tool']=='box' for o in cutters),'Cannot certify a square aperture without rectangular cutters.')
            args=dimensions.resolve(dict(project={},_cad=[['='+x for x in c['args']] for c in cutters],_internal=True,variables='\n'.join(f"{v['id']}={v['value']}" for v in m['variables'])))
            for a in args:
                lengths=sorted(abs(x-y) for x,y in zip(a[:3],a[3:]))
                need(lengths[0]<1e-7 and abs(lengths[1]-lengths[2])<1e-6,'Aperture is not square.')
    if 'slot' in want:eq('slot',sum(o['tool']=='cut' for o in d['construction']['operations']))
    if 'via' in want:
        vias=[r for r in rods if all(any(checks.touches(o,r[k]) for o in objects if o is not r and o['type'] in ('box','polygon')) for k in ('a','b'))]
        eq('via',len(vias))
    return traces

def parameter_request(rules,brief,f):
    """If port frames and a complete set of anchored solids are specified,
    ask only for free dimensions. Never infer a missing frame from a name."""
    w=values(rules)
    n=w.get('port',0);centers=w.get('centers mm',[])
    if not n or n>8 or len(centers)!=n or 'gap mm' not in w:return
    if w.get('cylinder')!=n*2 or w.get('wire') or 'air only' not in w:return
    if re.search(r'\b(?:supporting|substrate|sheet|plate|taper|bend|dielectric|additional|reflector|director|via|parasitic|other|hole|floating|ground plane|load)\b',brief,re.I):return
    axes=re.findall(r'(?:along|parallel to)\s+(?:the\s+)?([xyz])\b',brief,re.I)
    if len(axes)!=n:return
    import construction as cad
    fields={}
    for i in range(n):
        fields['length'+str(i+1)]=dict(type='number')
        fields['radius'+str(i+1)]=dict(type='number')
    guide=f'Provide initial dimensions in mm for each pair of opposite solid cylinders. Each length is for one individual arm measured from its terminal. A quarter free-space wavelength is {74.948/f:.4f} mm. Each radius must be positive and smaller than {w["gap mm"]*.4:.5g} mm. Use given dimensions when specified. Return numbers only in the requested JSON fields.'
    return guide,cad.record(**fields),axes

def bind(parameters,rules,axes):
    w=values(rules);ports=[];parts=[]
    for i,axis in enumerate(axes,1):
        ports.append(dict(axis=axis.upper(),center=w['centers mm'][i-1],gap=w['gap mm']))
        for sign,label in [(-1,'Minus'),(1,'Plus')]:
            parts.append(dict(id='solid'+str(i)+label,tool='cylindricalRod',anchor=sign*i,args=[parameters[f'length{i}'],parameters[f'radius{i}']]))
    return dict(name='Terminal assembly',ports=ports,parts=parts,missing=[],assumptions='Specified terminal frames and opposite solid cylinders. Review model-proposed arm lengths and radii.')


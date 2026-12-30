"""Model planning and independent postconditions for the shared construction editor."""
import copy, json, math, re
import construction as cad
from engine import need, build

def linked(model,brief):
    """Parameterize isolated coordinates. Preserve ports, stock and user sizes."""
    if model['variables'] or re.search(r'\bfixed\b|do not (?:resize|change)|exact dimensions',brief,re.I):
        return model
    m=copy.deepcopy(model)
    locked={0.0}
    for x,unit in re.findall(r'(\d*\.?\d+)\s*(mm|cm|mil|um|µm)\b',brief,re.I):
        locked.add(float(x)*{'mm':1,'cm':10,'mil':.0254,'um':.001,'µm':.001}[unit.lower()])
    positions={}
    ids={o['id'] for o in m['operations']}
    for o in m['operations']:
        tool,args=o['tool'],o['args']
        slots={'box':range(6),'rod':range(6),'wire':range(1,len(args)),'polygon':range(5,len(args))}.get(tool)
        for i,x in enumerate(args):
            try:value=float(x)
            except (ValueError,TypeError):return model
            k=abs(value)
            if slots is None or i not in slots:locked.add(k)
            else:positions.setdefault(k,[]).append((args,i,value))
    for k,uses in sorted(positions.items(),reverse=True):
        if not math.isfinite(k) or k<.01 or any(math.isclose(k,x,abs_tol=1e-7) for x in locked):continue
        # Equal lengths do not imply a constraint between different features.
        if len(uses)!=1:continue
        key='extent'+str(1+len(m['variables']))
        while key in ids:key='v'+key
        for args,i,v in uses:args[i]=('-' if v<0 else '')+key
        m['variables'].append(dict(id=key,value=k,low=.88*k,high=1.12*k,unit='mm'))
        if len(m['variables'])>=4:break
    return m

def check_request(d,brief,model):
    """Check explicit constraints against physical objects, independent of model prose."""
    import assembly
    s=brief.lower()
    objects=d['objects']
    ports=[o for o in objects if o['type']=='port']
    need(ports or re.search(r'\b(?:no ports?|without (?:a )?(?:feed|ports?)|geometry only|unpowered|passive geometry)\b',s),'Include a lumped port and attach its endpoints to separate conductors.')
    if ports:
        # Count standalone wire objects separately from arms when additional wires are requested.
        assembly.requirements(brief,d)
    if re.search(r'\b(?:free space|in air|no substrate)\b',s) and not re.search(r'\b(?:on|with) (?:a )?(?:dielectric|substrate)\b',s):
        need(not any(o.get('er') for o in objects),'Remove the unrequested dielectric.')
    if re.search(r'\b(?:holes?|cutouts?|cut-outs?)\b',s) and not re.search(r'\b(?:no|without) (?:any )?(?:holes?|cutouts?)',s):
        cuts=[o for o in model['operations'] if o['tool']=='cut']
        need(cuts,'Missing cut operation for requested opening.')
        if re.search(r'(?:hole|cutout).*?\beach\b',s):
            need(len(cuts)>=2 or any(o['tool'] in ('array','mirror','translate','rotate') and o['refs'][0] in {c['id'] for c in cuts} for o in model['operations']),'Cut each requested opening.')
    centers=re.findall(r'\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)',s)
    if centers and len(centers)==len(ports) and re.search(r'(?:gap|feed|port)s?.{0,45}centered at',s):
        for center in centers:
            need(any(math.dist([(a+b)/2 for a,b in zip(p['a'],p['b'])],list(map(float,center)))<1e-6 for p in ports),'Missing requested port center '+str(center))
    if 'orthogonal' in s and 'loop' not in s and len(ports)==2 and re.search(r'\b(?:pairs?|feeds?|ports?|axes)\b',s):
        axes=[next(i for i in range(3) if o['a'][i]!=o['b'][i]) for o in ports]
        need(axes[0]!=axes[1],'Requested feeds must be orthogonal.')
    wires=[o for o in objects if o['type']=='wire']
    if re.search(r'\bbent wires?\b|\bwire arms? (?:bend|turn)',s):
        need(any(len(o['pts'])>=3 for o in wires),'Missing requested wire bends.')
    if re.search(r'floating (?:\w+ )?wire\b',s):
        terminals=[p[t] for p in ports for t in ('a','b')]
        floating=[w for w in wires if not any(pt in terminals for pt in w['pts'])]
        need(floating,'The requested isolated wire is missing.')
        for ax,x in re.findall(r'floating (?:\w+ )?wire[^.;]*?\b([xyz])\s*=\s*(-?\d*\.?\d+)\s*mm',s):
            need(any(all(abs(v['xyz'.index(ax)]-float(x))<1e-6 for v in w['pts']) for w in floating),'Check the floating wire position.')
    for gap in re.findall(r'\bgaps? (?:of |is )?(\d*\.?\d+)\s*mm',s):
        need(any(math.isclose(math.dist(p['a'],p['b']),float(gap),abs_tol=1e-6) for p in ports),'Missing required feed gap.')
    if re.search(r'\b(?:waveguide|coaxial|microstrip)[ -]+(?:mode[ -]+)?ports?\b',s):
        raise ValueError('A lumped port cannot stand in for a requested modal port.')

def checked(model,brief,freq,span,source=False,settings=None,rules=None,progress=lambda phase:None):
    import requirements_ai as policy,rf_features
    rules=rules or []
    tested=[]
    launch=[]
    targets=policy.values(rules)
    settings=dict(settings or dict(freq=freq,span=span))
    if 'impedance ohm' in targets:settings['z0']=targets['impedance ohm']
    settings['designSpec']=dict(settings.get('designSpec') or {},requirements=rules)
    def preflight(d):
        progress("Checking requirements and feed contacts")
        tested.extend(policy.validate(d,rules))
        if not source:check_request(d,brief,model)
        build(d,geometry_only=True)
        import checks
        terminals=[]
        for o in d['objects']:
            if o['type']!='port':continue
            a,b=o['a'],o['b']
            k=next(i for i in range(3) if a[i]!=b[i])
            terminals.append((a,b,k))
            if o.get('symmetric'):terminals.append(([2*y-x for x,y in zip(a,b)],b,k))
        checks.check(d['objects'],terminals,0,[])
        launch.extend(rf_features.check_line(d,targets))
    result=cad.compile_model(model,settings or dict(freq=freq,span=span),preflight=preflight)
    result.update(measurements=tested,launchChecks=launch)
    d=result['project']
    cad.check(d)
    if not any(o['type']=='port' for o in d['objects']):
        result.update(sizingNote='Geometry only. Add and verify a feed before simulation.',verification='geometry only')
        return result
    import studio,nativecheck
    xml,info=build(d)
    need(info['cells']<=5000000,'Reduce the size or complexity below five million grid nodes.')
    need(studio.EXE,'Install openEMS before checking a driven design.')
    progress('Inspecting openEMS mesh and terminals')
    report=nativecheck.inspect(d,xml,info,studio.EXE)
    need(not report['errors'],' '.join(report['errors']))
    result.update(grid=info['cells'],warnings=list(dict.fromkeys(info['warnings']+report['warnings'])),
                  verification='openEMS mesh and terminal check only',components=report['components'],
                  sizingNote='' if result['dimensions'] else 'Dimensions locked. Edit the construction to enable tuning.')
    return result


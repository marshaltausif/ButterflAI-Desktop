"""Inspect native openEMS edge output before allocating a time-domain run."""
import base64,hashlib,subprocess,tempfile,threading,zlib,struct,math,re
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
import checks

def read_edges(file):
 root=ET.parse(file)
 data=root.find('AppendedData').text.strip()[1:]
 def load(tag):
    s=data[int(tag.get('offset')):]
    n=struct.unpack('<I',base64.b64decode(s[:8])[:4])[0]
    if not n:return np.array([],dtype=int)
    size=4*((4*(n+3)+2)//3)
    lengths=struct.unpack('<'+'I'*(n+3),base64.b64decode(s[:size]))[3:]
    raw=base64.b64decode(s[size:size+4*((sum(lengths)+2)//3)])
    out=[];pos=0
    for span in lengths:
        out.append(zlib.decompress(raw[pos:pos+span]));pos+=span
    return np.frombuffer(b''.join(out),dtype={'Float32':'<f4','Float64':'<f8','Int64':'<i8','Int32':'<i4'}[tag.get('type')])
 pts=load(root.find('.//Points/DataArray')).reshape(-1,3).astype(float)*1000
 edges=load(root.find('.//Lines/DataArray[@Name="connectivity"]')).reshape(-1,2)
 ends=load(root.find('.//Lines/DataArray[@Name="offsets"]'))
 if len(ends)!=len(edges) or not np.all(ends==np.arange(1,len(ends)+1)*2):raise ValueError('Unexpected native PEC line format')
 return pts,edges

def diagnose(d,pts,edges,info):
 errors=[];warnings=[];feeds=[]
 ports=[o for o in d['objects'] if o['type']=='port']
 mirrors=[]
 for idx,o in enumerate(ports[:]):
    if o.get('symmetric'):
        mirrors.append((idx,len(ports)))
        ports.append(dict(a=[round(2*y-x,7) for x,y in zip(o['a'],o['b'])],b=o['b']))
 finite=[o for o in d['objects'] if o.get('sigma',0)>0]
 if finite:warnings.append('Finite conductors are absent from the PEC graph. Inspect the material grid independently.')
 # Some VTK writers emit a separate vertex per segment. Merge exact shared coordinates.
 pts,inv=np.unique(pts,axis=0,return_inverse=True)
 edges=inv.ravel()[edges]
 graph=coo_matrix((np.ones(len(edges),dtype=np.int8),(edges[:,0],edges[:,1])),shape=(len(pts),len(pts)))
 count,labels=connected_components(graph,directed=False)
 tree=cKDTree(pts)
 tol=max(.000002,max((abs(v) for port in ports for key in ('a','b') for v in port[key]),default=1)*2e-7)
 if tol>info['minstep']*.2:warnings.append('Coordinate precision is close to the smallest cell. Move geometry nearer the origin.')
 for number,o in enumerate(ports,1):
    a,b=np.array(o['a']),np.array(o['b'])
    contacts=[]
    for end,p in enumerate([a,b],1):
        dist,idx=tree.query(p)
        if dist>tol:
            contacts.append(None)
            if any(checks.touches(x,p) for x in finite):warnings.append(f'Port {number} terminal {end} uses finite metal. PEC contact unverified.')
            else:errors.append(f'Port {number} terminal {end} at {p.tolist()} mm has no native PEC edge. Check for a lost metal feature or material overlap.')
        else:contacts.append(int(labels[idx])+1)
    axis=int(np.argmax(abs(a-b)));gap=abs(a[axis]-b[axis])
    if contacts[0] and contacts[0]==contacts[1]:
        if o.get('dcReturn') is False:errors.append(f'Port {number} has an unexpected conductive path between its terminals.')
        elif d.get('expectedPEC') and d.get('layout'):errors.append(f'Port {number} shorted across layers on the native mesh.')
        elif o.get('dcReturn') is not True:warnings.append(f'Port {number} terminals share a PEC path. Confirm this is an intentional DC return.')
    elif o.get('dcReturn') is True:errors.append(f'Port {number} is missing the requested DC return.')
    # Test for a continuous straight conducting chain across the entire gap.
    same=np.all(np.abs(np.delete(pts-a,axis,axis=1))<=tol,axis=1)
    lo,hi=sorted([a[axis],b[axis]])
    candidates=edges[same[edges].all(axis=1)]
    covered=lo
    for x,y in sorted(np.sort(pts[candidates,axis],axis=1).tolist()):
        if x<=covered+tol:covered=max(covered,y)
    if gap>2*tol and covered>=hi-tol:errors.append(f'Port {number} is bridged by PEC along the entire drive axis.')
    feeds.append(dict(port=number,components=contacts,gap=float(gap),expectedReturn=o.get('dcReturn')))
 for i,j in mirrors:
    a,b=feeds[i]['components']
    if not a or not b or a==b or [a,b]!=feeds[j]['components']:errors.append(f'Symmetric port {i+1} needs two connected outer returns isolated from the center strip.')
 driven={k for f in feeds for k in f['components'] if k}
 if count>len(driven):warnings.append(f'{count-len(driven)} PEC groups touch no terminal. Confirm intentional parasitic elements or inspect disconnected parts.')
 if d.get('expectedPEC') is not None and count!=d['expectedPEC']:errors.append(f'Expected {d["expectedPEC"]} PEC groups, found {count}. Check continuity or revise the declared design intent.')
 stride=max(1,math.ceil(len(edges)/6000))
 return dict(edges=len(edges),components=int(count),feeds=feeds,errors=errors,warnings=warnings,preview=pts[edges[::stride]].round(6).tolist(),stride=stride)

guard=threading.Lock()
cache={}
def inspect(d,xml,info,exe):
 key=hashlib.sha256((str(Path(exe).stat().st_mtime_ns)+str(d.get('expectedPEC'))+str(bool(d.get('layout')))+repr(info.get('warnings',[]))+repr([(o.get('dcReturn'),o.get('symmetric')) for o in d['objects'] if o['type']=='port'])+xml).encode()).hexdigest()
 with guard:
    if key in cache:return cache[key]
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);(root/'model.xml').write_text(xml)
        r=subprocess.run([exe,'model.xml','--no-simulation','--debug-PEC','--numThreads=2'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        log=r.stdout
        if re.search(r'(?im)^\s*(?:fatal|error)[: ]',log) or r.returncode not in (0,1) or 'Max. number of timesteps:' not in log or 'FDTD timestep is:' not in log:raise ValueError('Native preprocessing failed. '+log[-450:])
        file=root/'PEC_dump.vtp'
        if not file.exists():raise ValueError('Native PEC dump unavailable. Check metal assignments.')
        report=diagnose(d,*read_edges(file),info)
        import rfcheck
        report['errors'].extend(rfcheck.setup_blocks(d,info))
        report.update(hash=key)
        if re.search(r'(?im)unused primitive[^\n]*property:\s*(?:drivem?|loadm?\d+|[iu]m?\d+)!?',log):
            report['errors'].append('Native drive, load or probe missing. Check the feed alignment.')
        report['warnings'].extend(x[:240] for x in log.splitlines() if 'warning' in x.lower() or 'unused' in x.lower())
        m=re.search(r'Excitation signal length is:\s*(\d+)',log)
        if m and d['steps']<int(m[1]):report['errors'].append('The step budget truncates the excitation. Increase above '+m[1]+' steps.')
        cache.clear();cache[key]=report
        return report


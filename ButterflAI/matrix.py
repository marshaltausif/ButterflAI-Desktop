"""Batch one excitation per column and assemble a Touchstone 1.x matrix."""
from pathlib import Path
from engine import build,need
import studio,sys,json,math

def matrix(d,dest):
    count=sum(o['type']=='port' for o in d['objects'])
    need(studio.EXE and count,'Install openEMS and add at least one port.')
    cols=[];folders=[]
    for source in range(1,count+1):
        p=dict(d,active=source)
        xml,info=build(p)
        need(info['cells']<=5000000,'Local runner grid limit exceeded.')
        print('Solving column',source,'of',count,flush=True)
        studio.state.clear()
        studio.run(p,xml,info)
        need(studio.state['stage']=='done',studio.state.get('error','Solver stopped'))
        result=studio.state['result']
        folders.append(result['folder'])
        need(not result['warnings'],'Inspect '+result['folder']+': '+str(result['warnings']))
        cols.append(result['rows'])
    lines=['! openEMS numerical response. Check mesh convergence.','! Columns from '+', '.join(folders),'# GHz S RI R '+str(d['z0'])]
    error=0
    for k in range(len(cols[0])):
        # Touchstone 1.x uses S11 S21 S12 S22 for two ports, row-major for >2 ports.
        freq=cols[0][k][0]
        A=[[complex(*cols[j][k][i+3][:2]) for j in range(count)] for i in range(count)]
        error=max(error,max(abs(A[i][j]-A[j][i]) for i in range(count) for j in range(count)))
        rows=[[A[0][0],A[1][0],A[0][1],A[1][1]]] if count==2 else A
        for i,row in enumerate(rows):
            for a in range(0,len(row),4):
                lines.append((str(freq) if i==0 and a==0 else '')+' '+' '.join('%.12g %.12g'%(x.real,x.imag) for x in row[a:a+4]))
    lines.insert(1,'! Maximum reciprocity discrepancy abs(Sij-Sji) = %.6g'%error)
    out=Path(dest).with_suffix('.s%dp'%count)
    with out.open('x',encoding='ascii') as fp:fp.write('\n'.join(lines)+'\n')
    print(out,'max reciprocity discrepancy',error)
if __name__=='__main__':
    if len(sys.argv)!=3:sys.exit('python matrix.py project.json output_basename')
    matrix(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')),sys.argv[2])

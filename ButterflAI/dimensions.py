"""Bounded scalar formula evaluator. No Python expressions are executed."""
import ast,math,re,operator,copy
from engine import need
ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
scalar_functions={'sin':math.sin,'cos':math.cos,'atan':math.atan,'sqrt':math.sqrt,'exp':math.exp,'log':math.log,'abs':abs}
def resolve(req):
 d=copy.deepcopy(req['project']);values={'pi':math.pi};pending={}
 def number(n):
    need(type(n) in (int,float) and math.isfinite(n) and abs(n)<=1e9,'Non-finite or excessive dimension')
    return float(n)
 def expr(s):
    if not isinstance(s,str):return number(s)
    need(0<len(s)<=180,'Check expression length')
    units={'GHz':1,'MHz':.001,'Hz':1e-9,'mm':1,'cm':10,'um':.001,'mil':.0254,'m':1000}
    s=re.sub(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(GHz|MHz|Hz|mm|cm|um|mil|m)\b',lambda m:'('+m[1]+'*'+str(units[m[2]])+')',s)
    tree=ast.parse(s.strip(),mode='eval')
    need(sum(1 for _ in ast.walk(tree))<=64,'Use a shorter expression')
    def visit(node):
        if isinstance(node,ast.Call):
            need(isinstance(node.func,ast.Name) and node.func.id in scalar_functions and len(node.args)==1 and not node.keywords,'Only a supported one-argument math function is allowed.')
            x=visit(node.args[0])
            try:return number(scalar_functions[node.func.id](x))
            except (ValueError,OverflowError):raise ValueError('Invalid argument or range in '+node.func.id) from None
        if isinstance(node,ast.Constant):return number(node.value)
        if isinstance(node,ast.Name):
            if node.id not in values:raise KeyError(node.id)
            return values[node.id]
        if isinstance(node,ast.UnaryOp) and type(node.op) in (ast.UAdd,ast.USub):return (-1 if isinstance(node.op,ast.USub) else 1)*visit(node.operand)
        if isinstance(node,ast.BinOp) and type(node.op) in ops:return number(ops[type(node.op)](visit(node.left),visit(node.right)))
        raise ValueError('Use numbers, variable names, parentheses and + − * / only')
    return visit(tree.body)
 text=req['variables']
 need(isinstance(text,str) and len(text)<6000,'Too many variable definitions')
 for line in text.splitlines():
    if not line.strip():continue
    name,sep,s=line.partition('=');name=name.strip()
    need(sep and re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,30}',name) and name not in pending and name!='pi','Use unique variable names and name = value')
    pending[name]=s
 need(len(pending)<=64,'Use at most 64 variables')
 while pending:
    start=len(pending)
    for name,s in list(pending.items()):
        try:values[name]=expr(s)
        except KeyError:continue
        del pending[name]
    need(len(pending)<start,'Undefined or cyclic dimensions: '+', '.join(pending))
 if req.get('_cad') and isinstance(req['_cad'],list) and req.get('_internal') is True:
    def bind(x):
        if isinstance(x,list):return [bind(v) for v in x]
        if isinstance(x,dict):return {k:bind(v) for k,v in x.items()}
        if isinstance(x,str) and x.startswith('='):return expr(x[1:])
        return x
    return bind(req['_cad'])
 d['variables']=text
 idx=req['selected']
 need(type(idx)==int and 0<=idx<len(d['objects']),'Select a part')
 obj=d['objects'][idx];obj['formulas']=req['formulas']
 for o in d['objects']:
    f=o.get('formulas',{})
    need(isinstance(f,dict),'Expected dimension fields')
    def apply(s,t):
        if isinstance(t,list):
            need(isinstance(s,list) and len(s)==len(t),'Keep the same vertex and coordinate counts')
            return [apply(x,y) for x,y in zip(s,t)]
        return expr(s)
    for k,s in f.items():
        need(k in ('a','b','r','pts','h','z','er','loss','sigma') and k in o,'Unsupported property '+k)
        try:o[k]=apply(s,o[k])
        except KeyError as e:raise ValueError('Unknown variable '+str(e))
    if not f:o.pop('formulas',None)
 d.pop('recipe',None)
 return dict(project=d,values=values)

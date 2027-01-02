"""Grade exact retrieval and arithmetic semantics without executing generated code."""
import ast,json,re,sys,operator
from pathlib import Path
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Mod:operator.mod}
def expr(node,x):
    if isinstance(node,ast.Name) and node.id=='x':return x
    if isinstance(node,ast.Constant) and type(node.value) is int and abs(node.value)<=100000:return node.value
    if isinstance(node,ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](expr(node.left,x),expr(node.right,x))
    raise ValueError('unsupported expression')
def code(text,expected):
    j,a,b,c=expected
    text=re.sub(r'^\s*```(?:python|py)?\s*|\s*```\s*$','',text)
    try:
        fn,=ast.parse(text).body
        assert isinstance(fn,ast.FunctionDef) and fn.name=='transform' and not fn.decorator_list
        assert ast.unparse(fn.args)=='x'
        ret,=fn.body
        assert isinstance(ret,ast.Return)
        return all(expr(ret.value,x)==[(x*a+b)%c,((x+b)*a)%c,(x*a-b)%c][j] for x in [*range(-100,101),997,12345])
    except (AssertionError,ValueError,SyntaxError,ZeroDivisionError,TypeError):return False
def grade(values,answers):
    rows={}
    for name,text in values.items():
        expected=answers[name]
        if name.startswith('fetch'):
            got=re.findall(r'(?<!\d)\d{6}(?!\d)',text)
            rows[name]={'pass':got==list(map(str,expected)),'matches':sum(str(v)==w for v,w in zip(expected,got))}
        else:rows[name]={'pass':code(text,expected)}
    assert rows.keys()==answers.keys()
    return rows
def decode(root,tok):
    values={}
    for line in (root/'records.jsonl').open():
        r=json.loads(line)
        if not r['case'].startswith('score'):
            values[r['case']]=tok.decode(r['tokens']).split('<|im_end|>')[0].strip()
    return values
if __name__=='__main__':
    from tok import load
    tok=load(sys.argv[1])
    for d in map(Path,sys.argv[2:]):
        answers=json.loads(Path('answers.json').read_text())
        values=decode(d,tok)
        rows=grade(values,answers)
        print(d.name,sum(v['pass'] for k,v in rows.items() if k.startswith('fetch')),sum(v.get('matches',0) for v in rows.values()),sum(v['pass'] for k,v in rows.items() if k.startswith('code')))
        Path(d.name+'.json').write_text(json.dumps(dict(outputs=values,grades=rows),indent=2))

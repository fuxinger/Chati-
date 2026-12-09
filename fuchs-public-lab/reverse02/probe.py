"""Public, static-only parser comparison; no execution of target code."""
import ast, gzip, base64, hashlib, importlib.metadata as md, json, pathlib, subprocess, sys, time, statistics, tracemalloc
import parso
from tree_sitter import Language, Parser
import tree_sitter_python

out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
def git(*args):
    return subprocess.check_output(['git','--no-replace-objects',*args],timeout=20)
def sha(b): return hashlib.sha256(b).hexdigest()
repair= gzip.decompress(base64.b64decode(git('show','dbf7d63d116cd9cec31cb346d66e9eb0d17ea0f4:fuchs-pilot/repair/app.py.gz.b64'),validate=False))
assert sha(repair)=='cf96dbf8e5541b4ef8b4f153072e3a676ffcbf6601c0fecf5c7f2ded8f8c30d8'
(out/'RepairDesk.py').write_bytes(repair)
rank=pathlib.Path(sys.argv[2]).read_bytes()
assert hashlib.sha1(f'blob {len(rank)}\0'.encode()+rank).hexdigest()=='d20a28e82d82520ff23a9f4684a26b01f5e8d7d7'
(out/'rank_bm25.py').write_bytes(rank)
fixture=b'''from math import sqrt as root
def outer(x):
    def inner(y):
        return root(y)
    return inner(x)
class Worker:
    async def run(self, x):
        return outer(x)
    def other(self):
        return self.run(1)
def tail():
    return Worker()
'''
# Name and start line of definitions, including methods/nested/async functions.
expected={('outer',2),('inner',3),('Worker',6),('run',7),('other',9),('tail',11)}
parser=Parser(Language(tree_sitter_python.language()))
def ast_nodes(raw):
    tree=ast.parse(raw)
    return {(n.name,n.lineno) for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))},False
def ts_nodes(raw):
    root=parser.parse(raw).root_node; pending=[root]; defs=set()
    while pending:
        n=pending.pop(); pending.extend(n.named_children)
        if n.type in ('function_definition','class_definition'):
            name=n.child_by_field_name('name')
            defs.add((raw[name.start_byte:name.end_byte].decode(),n.start_point.row+1))
    return defs,root.has_error
def parso_nodes(raw):
    tree=parso.parse(raw.decode(),error_recovery=True); pending=[tree]; defs=set(); err=False
    while pending:
        n=pending.pop(); pending.extend(getattr(n,'children',[]))
        if n.type in ('funcdef','classdef'):
            defs.add((n.name.value,n.start_pos[0]))
        if n.type in ('error_node','error_leaf'): err=True
    return defs,err
methods={'ast':ast_nodes,'tree_sitter':ts_nodes,'parso':parso_nodes}
def collect(raw):
    rows={}
    for name,fn in methods.items():
        defs,err=fn(raw); times=[]
        for _ in range(9):
            start=time.perf_counter_ns(); fn(raw); times.append((time.perf_counter_ns()-start)/1e6)
        tracemalloc.start(); fn(raw); _,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
        rows[name]={'definitions':sorted(defs),'syntax_error':err,'median_ms':statistics.median(times),'python_traced_peak_bytes':peak}
    return rows
report={'task':'CP0113-ACTIONS-REVERSE-02','versions':{k:md.version(k) for k in ('tree-sitter','tree-sitter-python','parso')},'python':sys.version,'targets':{},'invalid':{},'limitations':['definition positions only; no semantic call/data flow proof','tracemalloc excludes native allocations','synthetic oracle, original-source agreement is not ground truth','no target code execution']}
for name,raw in [('fixture',fixture),('rank_bm25',rank),('repair',repair)]:
    rows=collect(raw); report['targets'][name]={'sha256':sha(raw),'bytes':len(raw),'results':rows}
    if name=='fixture':
        for method,r in rows.items():
            got=set(map(tuple,r['definitions']))
            assert got==expected and not r['syntax_error'],(method,got,expected)
    for r in rows.values(): assert not r['syntax_error']
# Partial editor input: two parsers recover a definition, strict AST rejects.
broken=b'def valid():\n    return 1\n\ndef broken(:\n'
for name,fn in methods.items():
    try:
        defs,err=fn(broken); assert err and ('valid',1) in defs
        report['invalid'][name]={'flagged':True,'recovered':sorted(defs)}
    except SyntaxError:
        assert name=='ast'; report['invalid'][name]={'flagged':True,'recovered':[]}
(out/'fixture.py').write_bytes(fixture)
(out/'probe.py').write_bytes(pathlib.Path(__file__).read_bytes())
(out/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:{m:len(v['definitions']) for m,v in r['results'].items()} for k,r in report['targets'].items()},indent=2))

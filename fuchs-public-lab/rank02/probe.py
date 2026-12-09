"""Public retrieval experiment. Only synthetic inputs and reviewed public sources."""
import ast, hashlib, importlib, json, math, os, random, re, resource, sqlite3, statistics, sys, time
from pathlib import Path

TASK = 'CP0113-ACTIONS-RANK-02'
PIN = '47aa3ddf8dc1ebeb7ef4e65f2b4536af44594099'
TREE = '77eafe76bcae138c62ac46e53cb8029a02b7092a'
source, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True, exist_ok=True)
def sha(b): return hashlib.sha256(b).hexdigest()
files = {}
for name, blob in [('rank_bm25.py','d20a28e82d82520ff23a9f4684a26b01f5e8d7d7'), ('tests/test_loading.py','97de83aedade0508232532b94f2808f52d7e1757')]:
    raw = (source/name).read_bytes()
    if hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest() != blob: raise ValueError('source mismatch')
    files[name] = {'blob':blob,'sha256':sha(raw)}
    dest = out/'original'/name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
license_raw = (source/'LICENSE').read_bytes()
(out/'original'/'LICENSE').write_bytes(license_raw)
files['LICENSE'] = {'sha256':sha(license_raw)}
sys.path.insert(0,str(source.resolve()))
import rank_bm25 as rank
import numpy as np
rank.cpu_count = lambda: 2  # bounded original tokenizer test; no algorithm change
sys.path.insert(0,str((source/'tests').resolve()))
original = importlib.import_module('test_loading')
original_tests = []
for name in sorted(n for n in vars(original) if n.startswith('test_')):
    getattr(original,name)(); original_tests.append(name)
classes = {n:getattr(rank,n) for n in ('BM25Okapi','BM25L','BM25Plus')}
report = {'task':TASK,'source_commit':PIN,'source_tree':TREE,'files':files,'original_tests':original_tests,'python':sys.version,'numpy':np.__version__,'sqlite':sqlite3.sqlite_version,'run':os.getenv('GITHUB_RUN_ID'),'commit':os.getenv('GITHUB_SHA'),'seed':11302,'ast':[],'boundaries':{},'experiments':[],'mutations':{}}
for node in ast.walk(ast.parse((source/'rank_bm25.py').read_text())):
    if isinstance(node,ast.ClassDef):
        report['ast'].append({'class':node.name,'line':node.lineno,'methods':[{'name':n.name,'lines':[n.lineno,n.end_lineno]} for n in node.body if isinstance(n,ast.FunctionDef)]})
for name, cls in classes.items():
    def outcome(fn):
        try:
            value=fn(); value=value.tolist() if hasattr(value,'tolist') else value
            if isinstance(value,list) and any(isinstance(v,float) and not math.isfinite(v) for v in value):
                return {'nonfinite':[str(v) for v in value]}
            return {'value':value}
        except Exception as e: return {'exception':type(e).__name__}
    report['boundaries'][name] = {'empty_corpus':outcome(lambda:cls([]).get_scores(['a'])), 'empty_documents':outcome(lambda:cls([[],[]]).get_scores(['a'])), 'negative_document_id':outcome(lambda:cls([['a'],['b']]).get_batch_scores(['b'],[-1])), 'absent_raw_top':outcome(lambda:cls([['a'],['b']]).get_top_n(['absent'],['a','b'],n=2))}

def corpus(n):
    rng=random.Random(11302+n)
    return [['common',f'doc{i:05d}',f'group{i%8}']+[f'noise{rng.randrange(64)}' for _ in range(16)] for i in range(n)]
def queries(n):
    rng=random.Random(42+n)
    return [[f'doc{i:05d}'] for i in rng.sample(range(n),24)]+[['absent'],[],['common'],['group3'],['common','absent']]
def oracle(docs,q): return {i for i,d in enumerate(docs) if set(q).intersection(d)}
def build(name,docs):
    if name=='FTS5':
        db=sqlite3.connect(':memory:'); db.execute("create virtual table docs using fts5(terms, tokenize='ascii')")
        db.executemany('insert into docs(rowid,terms) values(?,?)',((i+1,' '.join(d)) for i,d in enumerate(docs)))
        def query(q):
            if not q: return []
            if any(not re.fullmatch('[a-z0-9]+',t) for t in q): raise ValueError('invalid token')
            return [i-1 for i, in db.execute('select rowid from docs where docs match ? order by bm25(docs),rowid limit 5',(' OR '.join('"'+t+'"' for t in sorted(set(q))),))]
        return query,db.close
    model=classes[name](docs,k1=1.2,b=.75)
    sets=list(map(set,docs))
    def query(q):
        if any(not re.fullmatch('[a-z0-9]+',t) for t in q): raise ValueError('invalid token')
        q=sorted(set(q)); scores=model.get_scores(q)
        return sorted((i for i,d in enumerate(sets) if d.intersection(q)),key=lambda i:(-scores[i],i))[:5]
    return query,lambda:None

def check(docs,q,hits):
    expected=oracle(docs,q)
    assert len(hits)==min(5,len(expected)) and len(hits)==len(set(hits)) and set(hits)<=expected
    if len(expected)<=5: assert set(hits)==expected

for n in (64,512,2048):
    docs=corpus(n); qs=queries(n)
    for name in (*classes,'FTS5'):
        start=time.perf_counter(); query,close=build(name,docs); build_ms=(time.perf_counter()-start)*1000
        rows=[]
        for q in qs:
            hits=query(q); check(docs,q,hits); rows.append({'q':q,'hits':hits})
        rng=random.Random(700+n)
        for _ in range(100):
            q=rng.sample(['common','absent','group3',f'doc{rng.randrange(n):05d}','noise0'],rng.randrange(6)); check(docs,q,query(q))
        for q in [['"'],['x OR y'],['*']]:
            try: query(q)
            except ValueError: pass
            else: raise AssertionError('invalid token accepted')
        times=[]
        for _ in range(7):
            start=time.perf_counter()
            for q in qs: query(q)
            times.append((time.perf_counter()-start)*1000)
        close()
        report['experiments'].append({'documents':n,'method':name,'build_ms':build_ms,'median_batch_ms':statistics.median(times),'batch_ms':times,'cases':rows,'fuzz_cases':100,'invalid_cases':3})
# Mutation controls for the actual membership/size oracle, not coverage of upstream code.
docs=corpus(64); q=['doc00001']; query,close=build('FTS5',docs); good=query(q); check(docs,q,good); close()
for name,bad in {'drop':[], 'wrong':[2], 'duplicate':good*2,'extra':good+[2],'absent_false_hit':[1]}.items():
    try: check(docs,['absent'] if name=='absent_false_hit' else q,bad)
    except AssertionError: report['mutations'][name]='killed'
    else: raise AssertionError('surviving mutant: '+name)
report['process_peak_rss_kib_linux']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
report['limitations']=['synthetic membership oracle, not semantic relevance','shared process peak RSS is not per-method memory','timings are single-machine exploratory','no security certification','upstream boundary outcomes are observations, not fixes']
(out/'probe.py').write_bytes(Path(__file__).read_bytes())
(out/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
print(json.dumps({'task':TASK,'original_tests':original_tests,'experiments':len(report['experiments']),'mutations':report['mutations'],'boundaries':report['boundaries']},indent=2))

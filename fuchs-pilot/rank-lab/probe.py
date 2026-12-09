"""Public CP0113 bounded retrieval benchmark. No protected source or credentials."""
import ast, hashlib, json, math, os, re, runpy, sqlite3, subprocess, sys, time, statistics
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent
policy=json.loads((root/'policy.json').read_bytes())
out=Path(os.environ["RUNNER_TEMP"])/"rank-evidence"
out.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def words(s):
    s=re.sub(r'([a-z0-9])([A-Z])',r'\1 \2',s)
    return [x for x in re.findall(r'[a-z0-9]+',s.lower()) if x not in {'a','the','and','of','for','to','in','with'}]
def run(*a,cwd=None):return subprocess.check_output(a,cwd=cwd,timeout=90,stderr=subprocess.PIPE)
def fetch(key):
    p=policy[key];d=out.parent/key;d.mkdir()
    run("git","init","-q",str(d))
    run("git","-c","protocol.file.allow=never","-C",str(d),"fetch","--depth=1","--no-tags",p["repo"],p["commit"])
    assert run("git","-C",str(d),"rev-parse","FETCH_HEAD").decode().strip()==p["commit"]
    assert run("git","-C",str(d),"rev-parse","FETCH_HEAD^{tree}").decode().strip()==p["tree"]
    raw=run("git","-C",str(d),"ls-tree","-rlz",p["commit"])
    rows=[]
    for row in raw.split(b"\0"):
        if not row:continue
        m,n=row.split(b"\t",1);mode,kind,blob,size=m.decode().split();path=n.decode()
        assert mode in ("100644","100755") and kind=="blob" and not path.startswith("/") and ".." not in path.split("/") and ".git" not in path.split("/")
        rows.append((path,blob,int(size)))
    assert rows and len(rows)<=1000 and sum(r[2] for r in rows)<=p["max_bytes"]
    archive=run("git","-C",str(d),"archive","--format=tar.gz",p["commit"])
    assert len(archive)<=p["max_bytes"]
    (out/(key+".tar.gz")).write_bytes(archive)
    (out/(key+".tree.nul")).write_bytes(raw)
    return d,rows
wd,wrows=fetch("werkzeug");rd,rrows=fetch("rank_bm25")
def blob(d,key,path):return run("git","-C",str(d),"show",policy[key]["commit"]+":"+path)
# Only reviewed original module and the reviewed original tests, with no install hooks.
for name,expected in [("rank_bm25.py","d20a28e82d82520ff23a9f4684a26b01f5e8d7d7"),("tests/test_loading.py","97de83aedade0508232532b94f2808f52d7e1757")]:
    b=blob(rd,"rank_bm25",name);assert hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==expected
    f=rd/name;f.parent.mkdir(exist_ok=True);f.write_bytes(b)
sys.path.insert(0,str(rd))
from rank_bm25 import BM25Okapi
import importlib
sys.path.insert(0,str(rd/"tests"))
original=vars(importlib.import_module("test_loading"))
tests=[]
for name in ("test_corpus_loading","test_tokenizer"):
    original[name]();tests.append({"name":name,"pass":True})
docs=[]
for path,gitsha,size in wrows:
    if path.startswith("src/werkzeug/") and path.endswith(".py"):
        raw=blob(wd,"werkzeug",path);assert len(raw)==size and hashlib.sha1(f"blob {size}\0".encode()+raw).hexdigest()==gitsha
        tree=ast.parse(raw.decode(),filename=path)
        docs.append({"path":path,"blob":gitsha,"sha256":sha(raw),"text":raw.decode(),"functions":sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(tree)),"classes":sum(isinstance(n,ast.ClassDef) for n in ast.walk(tree)),"imports":sorted({n.module or "" for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}|{a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names})})
docs.sort(key=lambda x:x["path"])
assert docs
tokens=[words(d["text"])+words(d["path"]) for d in docs]
sets=list(map(set,tokens))
t=time.perf_counter();bm=BM25Okapi(tokens);bm_build=time.perf_counter()-t
t=time.perf_counter();db=sqlite3.connect(":memory:");db.execute("create virtual table docs using fts5(path UNINDEXED, terms, tokenize='ascii')");db.executemany("insert into docs(rowid,path,terms) values(?,?,?)",[(i+1,d["path"]," ".join(tokens[i])) for i,d in enumerate(docs)]);sql_build=time.perf_counter()-t
def query(q,method):
    terms=sorted(set(words(q)))
    if not terms or set(terms)&{"not","without","exclude","except"}:return []
    eligible={i for i,s in enumerate(sets) if len(s.intersection(terms))>=min(len(terms),max(2,math.ceil(len(terms)*.5)))}
    if method=="bm25":
        scores=bm.get_scores(terms);return [docs[i]["path"] for i in sorted(eligible,key=lambda i:(-scores[i],docs[i]["path"]))[:3]]
    match=" OR ".join('"'+s+'"' for s in terms)
    return [path for i,path in db.execute("select rowid,path from docs where docs match ? order by bm25(docs),path",(match,)) if i-1 in eligible][:3]
report={"schema":1,"task":policy["task"],"remote_commit":os.environ["GITHUB_SHA"],"run_id":os.environ["GITHUB_RUN_ID"],"policy_sha256":sha((root/"policy.json").read_bytes()),"python":sys.version,"sqlite":sqlite3.sqlite_version,"numpy":np.__version__,"original_tests":tests,"documents":[{k:v for k,v in d.items() if k!="text"} for d in docs],"methods":{}}
for method,build in [("bm25",bm_build),("fts5",sql_build)]:
    rows=[{"id":c["id"],"hits":query(c["q"],method)} for c in policy["cases"]];times=[]
    for _ in range(20):
        t=time.perf_counter()
        for c in policy["cases"]:query(c["q"],method)
        times.append(time.perf_counter()-t)
    report["methods"][method]={"rows":rows,"build_seconds":build,"median_16_query_seconds":statistics.median(times)}
for name in ("policy.json","probe.py"):(out/name).write_bytes((root/name).read_bytes())
(out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
assert sum(p.stat().st_size for p in out.iterdir())<=3_000_000
print(json.dumps({"documents":len(docs),"original_tests":tests,"methods":report["methods"]},indent=2))

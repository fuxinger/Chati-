"""Exact synthetic Repair Desk from CP0111, browser acceptance probe."""
import base64,gzip,hashlib,json,os,sys,threading,tempfile,time
from pathlib import Path
from wsgiref.simple_server import make_server
from playwright.sync_api import sync_playwright,expect
OUT=Path(os.environ["RUNNER_TEMP"])/"fuchs-repair-evidence";OUT.mkdir(exist_ok=True)
pin="cf96dbf8e5541b4ef8b4f153072e3a676ffcbf6601c0fecf5c7f2ded8f8c30d8"
raw=gzip.decompress(base64.b64decode(Path(__file__).with_name("app.py.gz.b64").read_text().strip(),validate=True))
assert hashlib.sha256(raw).hexdigest()==pin
ns={"__name__":"synthetic_fixture"};exec(compile(raw,"app.py","exec"),ns)
report={"schema":1,"fixture_sha256":pin,"commit":os.environ.get("GITHUB_SHA"),"engine":"chromium","browser":None,"tests":[]}
def check(name,fn):
 try:fn();report["tests"].append({"name":name,"status":"pass"});print("PASS",name,flush=True)
 except Exception as e:report["tests"].append({"name":name,"status":"fail","error":str(e)[:1000]});print("FAIL",name,str(e)[:500],flush=True)
def run(browser,base):
 report["browser"]=browser.version
 contexts=[browser.new_context(viewport={"width":1440,"height":900}) for _ in range(3)]
 errors=[];external=[]
 for ctx in contexts:
  def route(r):
   if not r.request.url.startswith(base+"/"):external.append(r.request.url);r.abort()
   else:r.continue_()
  ctx.route("**/*",route)
 pages=[ctx.new_page() for ctx in contexts]
 for page in pages:page.set_default_timeout(4000);page.on("pageerror",lambda e:errors.append(str(e)));page.goto(base)
 customer,other,agent=pages
 def login(page,user):
  page.get_by_label("User",exact=True).fill(user)
  page.get_by_label("Password").fill("synthetic-"+user)
  page.get_by_role("button",name="Sign in").click()
  expect(page.get_by_text("Signed in as "+user)).to_be_visible()
 def first():
  expect(customer.get_by_role("heading",name="Repair desk")).to_be_visible()
  expect(customer.get_by_label("User",exact=True)).to_be_visible()
  expect(customer.get_by_label("Password")).to_be_visible()
  login(customer,"customer")
 check("labelled_login",first)
 def create():
  customer.get_by_label("Ticket title").fill("Synthetic screen repair <tag>")
  customer.get_by_role("button",name="Create ticket").click()
  expect(customer.locator("article")).to_contain_text("Synthetic screen repair <tag>")
  expect(customer.locator("tag")).to_have_count(0)
 check("create_ticket_escaped",create)
 def isolate():
  login(other,"other")
  expect(other.locator("article")).to_have_count(0)
 check("customer_isolation",isolate)
 def csrf():
  assert customer.request.post(base+"/create",form={"title":"bad","csrf":"wrong"}).status==403
  customer.reload()
  expect(customer.locator("article")).to_have_count(1)
 check("csrf_rejected",csrf)
 def authorize():
  login(agent,"agent")
  expect(agent.locator("article")).to_contain_text("Synthetic screen repair")
  csrf=customer.locator("input[name=csrf]").first.input_value()
  assert customer.request.post(base+"/update",form={"csrf":csrf,"id":"1","version":"1","state":"working"}).status==403
 check("agent_role_required",authorize)
 def transition():
  agent.get_by_label("Priority").select_option("urgent")
  agent.get_by_role("button",name="Mark working").click()
  expect(agent.locator("article")).to_contain_text("Status: working")
  expect(agent.locator("article")).to_contain_text("Priority: urgent")
  csrf=agent.locator("input[name=csrf]").first.input_value()
  assert agent.request.post(base+"/update",form={"csrf":csrf,"id":"1","version":"1","state":"closed"}).status==409
  agent.get_by_role("button",name="Mark closed").click()
  expect(agent.locator("article")).to_contain_text("Status: closed")
  customer.reload()
  expect(customer.locator("article")).to_contain_text("Status: closed")
  agent.screenshot(path=str(OUT/"desktop.png"),full_page=True)
 check("state_transition_and_stale_write",transition)
 def mobile():
  agent.set_viewport_size({"width":390,"height":844})
  assert agent.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
  expect(agent.get_by_label("Ticket title")).to_be_visible()
  agent.screenshot(path=str(OUT/"mobile.png"),full_page=True)
 check("mobile_label_and_layout",mobile)
 def logout():
  customer.get_by_role("button",name="Sign out").click()
  expect(customer.get_by_role("button",name="Sign in")).to_be_visible()
  assert not external and not errors
 check("logout_no_external_or_js_errors",logout)
 for ctx in contexts:ctx.close()
try:
 with tempfile.TemporaryDirectory() as d:
  accounts={x:("synthetic-"+x,"agent" if x=="agent" else "customer") for x in ("customer","other","agent")}
  with make_server("127.0.0.1",0,ns["Desk"](Path(d)/"desk.sqlite",accounts)) as server:
   th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
   try:
    with sync_playwright() as p:
     b=p.chromium.launch(headless=True)
     try:run(b,"http://127.0.0.1:"+str(server.server_port))
     finally:b.close()
   finally:server.shutdown();th.join()
except Exception as e:report["infrastructure_error"]=str(e)[:1000]
finally:
 (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report),flush=True)
sys.exit(0 if len(report["tests"])==8 and all(t["status"]=="pass" for t in report["tests"]) and "infrastructure_error" not in report else 1)

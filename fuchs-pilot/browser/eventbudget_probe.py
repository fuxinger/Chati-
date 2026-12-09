"""Bounded CP0113 browser pilot, synthetic data only."""
import base64, gzip, hashlib, json, os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parent
ENGINE=os.environ.get("FUCHS_ENGINE","chromium")
assert ENGINE in ("chromium","firefox","webkit")
OUT=Path(os.environ["RUNNER_TEMP"])/"fuchs-browser-evidence"
OUT.mkdir(exist_ok=True)
raw=gzip.decompress(base64.b64decode((ROOT/"eventbudget.html.gz.b64").read_text().strip(),validate=True))
pin="a8fdce317f8783a02c838165f21e6bb1ec1d72a8a8fecce87ee1272d4f1f021d"
assert hashlib.sha256(raw).hexdigest()==pin
baseline_pin=pin
assert raw.count(b"</style>")==1
raw=raw.replace(b"</style>",b".layout>*{min-width:0}.scroll{max-width:100%}.layout{grid-template-columns:minmax(0,2fr) minmax(0,1fr)}@media(max-width:780px){.layout{grid-template-columns:minmax(0,1fr)}}\n</style>")
pin="59cd9b3077461aef58c2103e67832b2da5abcb136a4291f9c29a613d8aee1ea1"
assert hashlib.sha256(raw).hexdigest()==pin
app=OUT/"eventbudget.html";app.write_bytes(raw)
report={"schema":1,"baseline_sha256":baseline_pin,"fixture_sha256":pin,"commit":os.environ.get("GITHUB_SHA"),"tests":[],"browser":None,"engine":ENGINE}
def check(name,fn):
    t=time.monotonic()
    try:
        fn()
        report["tests"].append({"name":name,"status":"pass","seconds":round(time.monotonic()-t,3)})
        print("PASS",name,flush=True)
    except Exception as exc:
        report["tests"].append({"name":name,"status":"fail","error":str(exc)[:1500]})
        print("FAIL",name,str(exc)[:400],flush=True)
def click_confirm(page,selector):
    page.once("dialog",lambda d:d.accept())
    page.locator(selector).click()
def run(browser):
    report["browser"]=browser.version
    ctx=browser.new_context(viewport={"width":1440,"height":900},locale="de-DE",accept_downloads=True)
    page=ctx.new_page();page.set_default_timeout(4000)
    errors=[];external=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def route(r):
        if r.request.url.startswith(("http:","https:")):
            external.append(r.request.url);r.abort()
        else:r.continue_()
    ctx.route("**/*",route)
    page.goto(app.as_uri())
    def initial():
        expect(page.locator("h1")).to_have_text("Eventbudget")
        expect(page.locator("#rows tr")).to_have_count(4)
        expect(page.locator("#tiles .tile").nth(2).locator("strong")).to_contain_text("4.675,00")
        expect(page.locator("#tiles .tile").nth(3).locator("strong")).to_contain_text("1.325,00")
        page.screenshot(path=str(OUT/"desktop.png"),full_page=True)
    check("desktop_initial_totals",initial)
    def add():
        page.locator("#title").fill("Testposition")
        page.locator("#category").select_option("Technik")
        page.locator("#planned").fill("125,50")
        page.locator("#actual").fill("100,25")
        page.locator("#paid").check()
        page.locator("#submitItem").click()
        expect(page.locator("#rows tr")).to_have_count(5)
        expect(page.locator("#tiles .tile").nth(2).locator("strong")).to_contain_text("4.775,25")
    check("add_item_and_totals",add)
    def edit():
        row=page.locator("#rows tr").filter(has_text="Testposition")
        row.get_by_role("button",name="Bearbeiten").click()
        page.locator("#actual").fill("120,75")
        page.locator("#paid").uncheck()
        page.locator("#submitItem").click()
        expect(row).to_contain_text("120,75")
        expect(page.locator("#tiles .tile").nth(4).locator("strong")).to_contain_text("2.845,75")
    check("edit_item_unpaid",edit)
    def persistence():
        page.reload()
        expect(page.locator("#rows tr").filter(has_text="Testposition")).to_contain_text("120,75")
    check("file_uri_reload_persistence",persistence)
    def bad_input():
        page.locator("#title").fill("Invalid")
        page.locator("#planned").fill("-10")
        page.locator("#actual").fill("0")
        page.locator("#submitItem").click()
        expect(page.locator("#status")).to_contain_text("Betrag ungültig")
        expect(page.locator("#rows tr")).to_have_count(5)
    check("reject_negative_amount",bad_input)
    def export():
        with page.expect_download() as dl:
            page.locator("#export").click()
        saved=json.loads(Path(dl.value.path()).read_text())
        assert saved["version"]==2 and len(saved["items"])==5
        assert any(i["title"]=="Testposition" and i["actual"]==12075 for i in saved["items"])
    check("json_export_download",export)
    def invalid_import():
        page.locator("#file").set_input_files({"name":"invalid.json","mimeType":"application/json","buffer":b'{"__proto__":{"polluted":true}}'})
        expect(page.locator("#status")).to_contain_text("Unzulässiger Schlüssel")
        expect(page.locator("#rows tr")).to_have_count(5)
        assert page.evaluate("Object.prototype.polluted === undefined")
    check("reject_poisoned_import_preserve_data",invalid_import)
    def remove():
        page.once("dialog",lambda d:d.accept())
        page.locator("#rows tr").filter(has_text="Testposition").get_by_role("button",name="Löschen").click()
        expect(page.locator("#rows tr")).to_have_count(4)
    check("delete_confirmed",remove)
    def migrate():
        data={"version":1,"name":"Migration","limit":100000,"items":[{"id":"v1","title":"Altbestand","category":"Raum","planned":25000,"actual":20000}]}
        page.once("dialog",lambda d:d.accept())
        page.locator("#file").set_input_files({"name":"v1.json","mimeType":"application/json","buffer":json.dumps(data).encode()})
        expect(page.locator("#rows tr")).to_have_count(1)
        expect(page.locator("#rows tr")).to_contain_text("Altbestand")
        expect(page.locator("#tiles .tile").nth(4).locator("strong")).to_contain_text("200,00")
    check("v1_import_migration",migrate)
    def reset():
        click_confirm(page,"#reset")
        expect(page.locator("#rows tr")).to_have_count(4)
    check("reset_demo",reset)
    def mobile():
        page.set_viewport_size({"width":390,"height":844})
        widths=page.evaluate("({page:document.documentElement.scrollWidth,viewport:innerWidth,table:document.querySelector(\'.scroll\').scrollWidth,container:document.querySelector(\'.scroll\').clientWidth})")
        report["mobile_widths"]=widths
        page.screenshot(path=str(OUT/"mobile.png"),full_page=True)
        assert widths["page"]<=widths["viewport"]+1,widths
        expect(page.locator("#submitItem")).to_be_visible()
        page.screenshot(path=str(OUT/"mobile.png"),full_page=True)
    check("mobile_layout_no_page_overflow",mobile)
    def no_external():
        assert not external,external
        assert not errors,errors
    check("no_external_requests_or_js_errors",no_external)
    ctx.close()
try:
    with sync_playwright() as p:
        browser=getattr(p,ENGINE).launch(headless=True)
        try:run(browser)
        finally:browser.close()
except Exception as exc:
    report["infrastructure_error"]=str(exc)[:1500]
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps(report,ensure_ascii=False),flush=True)
    app.unlink(missing_ok=True)
sys.exit(0 if len(report["tests"])==12 and all(t["status"]=="pass" for t in report["tests"]) and "infrastructure_error" not in report else 1)

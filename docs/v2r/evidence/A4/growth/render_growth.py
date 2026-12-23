"""Rasterize original SVGs with a local Chrome and check board sizes, text bounds and off-site access."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright
def main(root):
 records={}
 with sync_playwright() as p:
  browser=p.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-component-update","--disable-sync"])
  for stem,size in [("S01-system",(1800,1160)),("S02-site",(1920,1360))]:
   ctx=browser.new_context(viewport={"width":size[0],"height":size[1]},device_scale_factor=1,service_workers="block")
   doc=root/(stem+".svg");pg=ctx.new_page();bad=[]
   def route(r):
    if r.request.url!=doc.as_uri():bad.append(r.request.url);r.abort()
    else:r.continue_()
   ctx.route("**/*",route)
   pg.goto(doc.as_uri(),wait_until="load");pg.wait_for_function("document.documentElement.tagName==='svg'")
   pg.evaluate("document.fonts.ready");pg.screenshot(path=root/(stem+".png"),scale="css")
   out=pg.evaluate("""() => {let nodes=[...document.querySelectorAll('text')]; return {labels:nodes.length,canvas:[innerWidth,innerHeight],
     out_of_view:nodes.filter(n=>{let r=n.getBoundingClientRect();return r.left < -0.5 || r.top < -0.5 || r.right>innerWidth+.5 || r.bottom>innerHeight+.5}).map(n=>n.textContent),
     mode:'static SVG concept',network_dependencies:document.querySelectorAll('image,script,foreignObject').length};}""")
   assert out["canvas"]==list(size) and not out["out_of_view"] and not bad and out["network_dependencies"]==0,out
   records[stem]=out;ctx.close()
  records["browser"]=browser.version;browser.close()
 (root/"render-check.json").write_bytes((json.dumps(records,indent=2,ensure_ascii=False)+"\n").encode("utf8"))
if __name__=="__main__":
 ap=argparse.ArgumentParser();ap.add_argument("folder",nargs="?",type=Path,default=Path(__file__).resolve().parent);main(ap.parse_args().folder.resolve())

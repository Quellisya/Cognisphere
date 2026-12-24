"""Copy only original, successful A10 hardware captures and publish them without re-encoding."""
import argparse,hashlib,json
from pathlib import Path
from serve import A10,allowed

def sha(data): return hashlib.sha256(data).hexdigest()
def demand(test,reason):
    if not test:raise ValueError(reason)

def plan(sources):
    files={}
    for name in ("east","west","compat"):
        folder=sources[name].resolve(strict=True)
        receipt=folder/"capture.json";raw=receipt.read_bytes();d=json.loads(raw)
        demand(d.get("ok") is True and d.get("group")==name and d.get("backend")==("webgl2" if name=="compat" else "webgpu"),f"{name}: hardware capture did not pass")
        net=d["network"]
        demand(not any(net[k] for k in ("external","writes","errors","bad")),f"{name}: unsolicited browser error, write or request")
        for url,h in net["sha256"].items():
            current=allowed(url);demand(current is not None and sha(current.read_bytes())==h,f"{name}: served source changed: {url}")
        for item in d["images"].values():
            fn=item["file"];demand(Path(fn).name==fn and fn.endswith(".png"),"invalid native filename")
            b=(folder/fn).read_bytes();demand(len(b)==item["bytes"] and sha(b)==item["sha256"],f"{name}: native PNG changed: {fn}")
            files[A10/"runtime/results"/name/fn]=b
        if name!="compat":
            m=d["motion"];fn=m["file"];demand(fn=="manual-flight.webp","invalid motion filename")
            b=(folder/fn).read_bytes();demand(sha(b)==m["encodedSha256"],f"{name}: manual animation changed")
            files[A10/"runtime/results"/name/fn]=b
        files[A10/"runtime/results"/name/"capture.json"]=raw
    return files

def package(sources):
    files=plan(sources)
    for p,b in files.items():
        demand(p.resolve().is_relative_to(A10.resolve()),"invalid destination")
        demand(not p.exists() or p.read_bytes()==b,f"refusing to overwrite differing evidence: {p.name}")
    for p,b in files.items():
        if not p.exists():
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open("xb") as f:f.write(b)
        demand(sha(p.read_bytes())==sha(b),f"copy mismatch: {p.name}")
    return {"authoritativeFiles":len(files),"bytes":sum(map(len,files.values()))}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("east","west","compat"):p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(package(vars(p.parse_args()))))

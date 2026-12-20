"""Versioned public interchange, deliberately independent of backups and private records."""
import json
import re
import unicodedata
from uuid import uuid4

FORMAT = "cognisphere.public.v1"
COLORS = ("#88ccff", "#ffbb55", "#de99ff")
FORMS = ("自动", "星云", "星团", "双星")


def require(value):
    if not value:
        raise ValueError("Invalid public template")


def clean_name(name):
    require(isinstance(name, str) and 0 < len(name.strip()) <= 80 and
            all(not unicodedata.category(c).startswith("C") for c in name))
    return name.strip()


def walk(sky, chosen):
    ids = {b["id"] for b in sky}
    require(set(chosen) <= ids)
    keep = set(chosen)
    while True:
        more = {b["id"] for b in sky if b["parent"] in keep} - keep
        if not more:
            return [b for b in sky if b["id"] in keep]
        keep.update(more)


def reference(value):
    # Explicit bibliographic identifiers only: never accept raw URLs, filenames or local attachments.
    return isinstance(value,str) and re.fullmatch(r"(?:ISBN:(?:[0-9]{13}|[0-9]{9}[0-9X])|arXiv:[0-9]{4}\.[0-9]{4,5}(?:v[1-9][0-9]*)?)",value)


def export_template(sky, selected, appearance, resources, routes):
    items = walk(sky, selected)
    ids = {b["id"]:str(i+1) for i,b in enumerate(items)}
    nodes = []
    for b in items:
        node = dict(id=ids[b["id"]],parent=ids.get(b["parent"],""),name=clean_name(b["name"]),kind=b["kind"])
        if appearance:
            node["appearance"] = {k:b.get(k,"自动") for k in ("x","y","color","form")}
        nodes.append(node)
    out = dict(format=FORMAT, nodes=nodes,
               resources=[dict(node=ids[n],reference=r) for n,r in resources if n in ids and reference(r)],
               routes=[dict(source=ids[a],target=ids[b]) for a,b in routes if a in ids and b in ids and a!=b])
    validate(out)
    return out


def validate(p):
    require(isinstance(p,dict) and set(p)=={"format","nodes","resources","routes"} and p["format"]==FORMAT)
    for k in ("nodes","resources","routes"):
        require(isinstance(p[k],list) and len(p[k])<=2000)
    ids = {}
    for b in p["nodes"]:
        require(isinstance(b,dict) and set(b) in ({"id","name","parent","kind"},{"id","name","parent","kind","appearance"}))
        require(isinstance(b["id"],str) and re.fullmatch(r"[1-9][0-9]{0,4}",b["id"]) and b["id"] not in ids and isinstance(b["parent"],str))
        clean_name(b["name"])
        require(b["kind"] in ("星系","天体"))
        if "appearance" in b:
            a=b["appearance"]
            require(isinstance(a,dict) and set(a)=={"x","y","color","form"} and a["color"] in COLORS and a["form"] in FORMS
                    and all(type(a[k]) is int and 0<=a[k]<=100 for k in ("x","y")))
        ids[b["id"]] = b["parent"]
    checked=set()
    for n in ids:
        seen=set()
        while n and n not in checked:
            require(n in ids and n not in seen)
            seen.add(n)
            n=ids[n]
        checked.update(seen)
    for r in p["resources"]:
        require(isinstance(r,dict) and set(r)=={"node","reference"} and r["node"] in ids and reference(r["reference"]))
    for r in p["routes"]:
        require(isinstance(r,dict) and set(r)=={"source","target"} and r["source"] in ids and r["target"] in ids and r["source"]!=r["target"])

def import_plan(sky,p,chosen):
    validate(p)
    require(isinstance(chosen,list) and chosen and len(chosen)<=2000)
    items=walk(p["nodes"],chosen)
    mapped={"":""}
    pending={b["id"]:b for b in items}
    out=list(sky)
    key=lambda b,parent:(parent, b["kind"],unicodedata.normalize("NFKC",b["name"].strip()).casefold())
    known={key(b,b["parent"]):b["id"] for b in sky}
    duplicates=[]
    while pending:
        for uid,b in list(pending.items()):
            parent=b["parent"]
            if parent in pending:
                continue
            pid=mapped.get(parent,"")
            ident=key(b,pid)
            if ident in known:
                local=known[ident]
                duplicates.append(b["name"])
            else:
                local=known[ident]=str(uuid4())
                out.append(dict(id=local,parent=pid,name=b["name"].strip(),kind=b["kind"],
                    **b.get("appearance",dict(x=50,y=50,color=COLORS[0],form=FORMS[0]))))
            mapped[uid]=local
            del pending[uid]
    refs=[(mapped[r["node"]],r["reference"]) for r in p["resources"] if r["node"] in mapped]
    routes=[(mapped[r["source"]],mapped[r["target"]]) for r in p["routes"]
            if r["source"] in mapped and r["target"] in mapped and mapped[r["source"]]!=mapped[r["target"]]]
    return out,refs,routes,duplicates


def router(current,database,authorize):
    from fastapi import APIRouter, Depends, Header, HTTPException
    from sqlalchemy import text
    from pathlib import Path
    from urllib.parse import unquote
    api=APIRouter(prefix="/api/v1/public-template",dependencies=[Depends(authorize)])

    @api.post("/{action}")
    def transfer(action:str,data:dict,x_workspace:str=Header()):
        root=Path(json.loads(current.read_text("utf8"))["path"])
        if str(root)!=unquote(x_workspace):
            raise HTTPException(409)
        try:
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                db.exec_driver_sql("CREATE TABLE IF NOT EXISTS public_refs (node TEXT, ref TEXT, PRIMARY KEY(node,ref))")
                db.exec_driver_sql("CREATE TABLE IF NOT EXISTS public_routes (source TEXT,target TEXT,PRIMARY KEY(source,target))")
                sky=json.loads(db.scalar(text("SELECT data FROM sky WHERE id=1")) or "[]") if db.dialect.has_table(db,"sky") else []
                refs=[tuple(r) for r in db.exec_driver_sql("SELECT node,ref FROM public_refs")]
                paths=[tuple(r) for r in db.exec_driver_sql("SELECT source,target FROM public_routes")]
                if action=="catalog":
                    return dict(resources=refs,routes=paths)
                if action=="export":
                    resources=data.get("resources",[])
                    routes=data.get("routes",[])
                    require(len(resources)<=2000 and len(routes)<=2000)
                    for n,r in resources: require(reference(r))
                    return export_template(sky,data["selected"],data["appearance"] is True,resources,routes)
                require(action in ("preview","import"))
                out,refs,paths,duplicates=import_plan(sky,data["template"],data["selected"])
                if action=="import":
                    db.exec_driver_sql("CREATE TABLE IF NOT EXISTS sky (id INTEGER PRIMARY KEY,data TEXT NOT NULL)")
                    db.exec_driver_sql("INSERT OR REPLACE INTO sky VALUES (1,?)",(json.dumps(out),))
                    for r in refs: db.exec_driver_sql("INSERT OR IGNORE INTO public_refs VALUES (?,?)",r)
                    for r in paths: db.exec_driver_sql("INSERT OR IGNORE INTO public_routes VALUES (?,?)",r)
                return dict(added=len(out)-len(sky),duplicates=duplicates,resources=len(refs),routes=len(paths))
        except (TypeError,KeyError,ValueError) as e:
            raise HTTPException(422,"无效的公开模板或分支") from e
    return api

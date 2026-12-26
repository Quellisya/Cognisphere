"""R07 actual legacy-to-new hydrology protection; zero provider calls.

Create the old fixture through unmodified R05 backend Git snapshot and actual
HTTP APIs (never inject DB rows). The preserved fixture can be opened by the
independent browser reviewer. Negative checks operate on a separate copy.
"""
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile
import argparse
import json
import shutil
import subprocess

import b1_workspace_api as b1
from b1_workspace_api import ok, status, capture, select, body, save
from c3_approval_api import full

REPO=Path(__file__).resolve().parents[1]
OLD="2c8ccff25eade8549523591a7dfaea1c11b18724"
DOMAIN="/api/v2/domain"
SURFACE="/api/v2/surface"
LIFE=SURFACE+"/lifecycle"
COORDS={"temperate-coast":(415,-280),"rocky-highland":(445,-260),"wetland-archipelago":(430,-130)}


@contextmanager
def old_service(home):
    """The actual R05 Python server, with only an index stub copy for B1's landing check."""
    with TemporaryDirectory(prefix="d1-r05-snapshot-") as tmp:
        repo=Path(tmp)
        names=subprocess.check_output(["git","ls-tree","--name-only",OLD],cwd=REPO,text=True).splitlines()
        py=[n for n in names if n.endswith(".py") and "/" not in n]
        data=subprocess.check_output(["git","archive","--format=zip",OLD,*py],cwd=REPO)
        with ZipFile(BytesIO(data)) as z:
            for n in z.namelist():
                assert n in py
                (repo/n).write_bytes(z.read(n))
        # Backend-only fixture: never claim an old UI was built or used.
        dist=repo/"frontend"/"dist"
        dist.mkdir(parents=True)
        shutil.copyfile(REPO/"frontend"/"dist"/"index.html",dist/"index.html")
        before=b1.REPO
        b1.REPO=repo
        try:
            with b1.service(home) as c:
                yield c
        finally:
            b1.REPO=before


def post(c,ws,url,**kw):
    return c.post(url,json={"path":str(ws),**kw})


def get(c,ws,url,**kw):
    return ok(c.get(url,params={"path":str(ws),**kw}))


def move(c,ws,plot,x,z):
    data=dict(planetId=plot["planetId"],plotId=plot["id"],x=x,z=z)
    p=ok(post(c,ws,SURFACE+"/move-preview",**data))
    ok(post(c,ws,SURFACE+"/move",**data,previewToken=p["previewToken"]))
    return get(c,ws,SURFACE,planetId=plot["planetId"])["plots"]


def plot_by_id(rows,pid):
    return next(p for p in rows if p["id"]==pid)


def note(c,ws,nid):
    return get(c,ws,"/api/v2/library/note/"+nid)["note"]


def establish(c,ws,family,reuse=None):
    title="R05 合成水文旧址 "+family
    items=[dict(id="old",name=title)]
    if reuse:
        items.append(dict(id="shared",name=reuse["name"],noteId=reuse["noteId"]))
    draft=ok(post(c,ws,DOMAIN+"/preview",mode="domain",galaxyName="旧域 "+family,
                  planetName="旧星 "+family,visualType=family,knowledge=items))
    assert not draft["blocking"],draft
    result=ok(post(c,ws,DOMAIN+"/"+draft["proposalId"]+"/confirm",version=draft["version"],requestKey=str(uuid4())))
    plot=get(c,ws,SURFACE,planetId=result["focusId"])["plots"][0]
    return plot,draft["proposalId"]


def fixture(out):
    if out.exists():
        raise FileExistsError(out)
    out.mkdir(parents=True)
    home,ws=out/"legacy-home",out/"workspace"
    entries={}
    with old_service(home) as c:
        ok(c.post("/api/workspace",json={"path":str(ws),"name":"R05 真实历史地块合成验收"}))
        first=None
        for family,(x,z) in COORDS.items():
            plot,proposal=establish(c,ws,family,first if family=="rocky-highland" else None)
            if first is None:
                first=plot
            actual=plot_by_id(move(c,ws,plot,x,z),plot["id"])
            assert (actual["x"],actual["z"])==(x,z) and actual["id"]==plot["id"]
            entries[family]={"plot":actual,"first":[plot["x"],plot["z"]],"original":note(c,ws,actual["noteId"]),
                "proposalId":proposal,
                "recipe":get(c,ws,DOMAIN+"/environment",planetId=actual["planetId"])["environmentRecipe"]}
        # An older untyped planet has no freshwater rules and retains old placement behavior.
        legacy=body("R05 未指定配方",kind="天体")
        existing=ok(c.get("/api/session"))["bodies"]
        ok(save(c,ws,[*existing,legacy]))
        raw=ok(capture(c,ws,"# R05 兼容旧星原文\n未指定配方。"))
        d=dict(planetId=legacy["id"],noteId=raw["id"])
        pr=ok(post(c,ws,SURFACE+"/place-preview",**d))
        ok(post(c,ws,SURFACE+"/place",**d,previewToken=pr["previewToken"]))
        plot=get(c,ws,SURFACE,planetId=legacy["id"])["plots"][0]
        actual=plot_by_id(move(c,ws,plot,415,-280),plot["id"])
        entries["legacy"]={"plot":actual,"original":note(c,ws,actual["noteId"]),"recipe":None}
        assert get(c,ws,DOMAIN+"/environment",planetId=legacy["id"])["legacy"]
    record={"boundary":"actual unmodified R05 API, isolated synthetic data; no direct DB writes/provider/browser",
            "sourceCommit":OLD,"workspace":str(ws),"entries":entries}
    (out/"fixture.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf8")
    return record


def case(record,out):
    receipt=[]
    with TemporaryDirectory(prefix="d1-r07-api-") as tmp:
        tmp=Path(tmp);home=tmp/"home";ws=tmp/"workspace"
        shutil.copytree(record["workspace"],ws)
        entries=record["entries"]
        with b1.service(home) as c:
            ok(select(c,ws))
            sess=ok(c.get("/api/session"))
            protection={}
            snapshot=full(ws)
            for family,item in entries.items():
                plot=item["plot"]
                payload=dict(planetId=plot["planetId"])
                row=ok(post(c,ws,SURFACE+"/hydrology-protection",**payload))
                assert set(row)=={"workspaceId","planetId","revision","footprints"} and row["workspaceId"]==sess["workspaceId"]
                assert row["planetId"]==plot["planetId"] and len(row["revision"])==64
                assert row["footprints"]==([] if family=="legacy" else [dict(x=plot["x"],z=plot["z"])]),row
                actual=plot_by_id(get(c,ws,SURFACE,planetId=plot["planetId"])["plots"],plot["id"])
                assert actual==plot and note(c,ws,plot["noteId"])==item["original"]
                protection[family]=row
            assert full(ws)==snapshot
            receipt.append(dict(check="historic footprints persisted, three types and legacy, read-only",
                rows=protection))
            # Real scope denial. Headers valid except token, and a false planet ID.
            p=entries["temperate-coast"]["plot"]
            status(c.post(SURFACE+"/hydrology-protection",json={"path":str(ws),"planetId":p["planetId"]},
                          headers={"X-Session":"invalid-r07"}),403)
            status(post(c,ws,SURFACE+"/hydrology-protection",planetId=str(uuid4())),404)
            assert full(ws)==snapshot
            for family in COORDS:
                p=entries[family]["plot"]
                # Distinct coordinates still in the real conservative corridor.
                data=dict(planetId=p["planetId"],plotId=p["id"],x=p["x"]+65,z=p["z"])
                status(post(c,ws,SURFACE+"/move-preview",**data),409)
                status(post(c,ws,SURFACE+"/move",**data,previewToken="0"*64),409)
            assert full(ws)==snapshot
            receipt.append(dict(check="three-family new river-region move preview/confirm 409, stale token/unknown planet denied, no writes"))
            # Ordinary creation uses legal deterministic allocation; it cannot
            # alter a pre-existing anonymous protection footprint.
            p=entries["temperate-coast"]["plot"]
            created=ok(capture(c,ws,"# R07 新增普通知识\n合成。"))
            d=dict(planetId=p["planetId"],noteId=created["id"])
            pr=ok(post(c,ws,SURFACE+"/place-preview",**d))
            ok(post(c,ws,SURFACE+"/place",**d,previewToken=pr["previewToken"]))
            rows=get(c,ws,SURFACE,planetId=p["planetId"])["plots"]
            new=next(x for x in rows if x["noteId"]==created["id"])
            assert (new["x"],new["z"])==(-60,-64)
            assert ok(post(c,ws,SURFACE+"/hydrology-protection",planetId=p["planetId"]))==protection["temperate-coast"]
            receipt.append(dict(check="ordinary create legal, new knowledge retains protected geometry",position=[new["x"],new["z"]]))
            # Leaving an old wet corridor for dry land must not move the
            # historic protection site, even after physically restarting.
            rocky=entries["rocky-highland"]["plot"]
            moved=plot_by_id(move(c,ws,rocky,-60,-64),rocky["id"])
            assert moved["id"]==rocky["id"] and moved["noteId"]==rocky["noteId"]
            assert ok(post(c,ws,SURFACE+"/hydrology-protection",planetId=rocky["planetId"]))==protection["rocky-highland"]
            assert note(c,ws,rocky["noteId"])==entries["rocky-highland"]["original"]
            receipt.append(dict(check="historical river island remains after explicit move to dry land",old=protection["rocky-highland"],new=[moved["x"],moved["z"]]))
            # Migration of legacy/outside first city source is covered by the
            # same path, with explicit previewed relocation at the target.
            # Isolate other primary plots to avoid deleting a planet that
            # has more than the explicitly selected shared knowledge.
            src=entries["temperate-coast"]["plot"]
            # Ordinary new note on source above would add a primary; migrate
            # that new one to the explicit shared destination by existing
            # C4 ordinary domain link before lifecycle if not present.
            # Instead verify migration in a fresh copied fixture below.
            before_restart=full(ws)
        with b1.service(home) as c:
            ok(select(c,ws))
            assert ok(post(c,ws,SURFACE+"/hydrology-protection",planetId=rocky["planetId"]))==protection["rocky-highland"]
            assert full(ws)==before_restart
            other=tmp/"other"
            ok(c.post("/api/workspace",json={"name":"隔离另一工作区","path":str(other)}))
            status(post(c,ws,SURFACE+"/hydrology-protection",planetId=p["planetId"]),409)
        # Use unmodified copy for migration with one primary and a real
        # existing shared destination, preserving original and history.
        mws=tmp/"migration-workspace";mh=tmp/"migration-home"
        shutil.copytree(record["workspace"],mws)
        with b1.service(mh) as c:
            ok(select(c,mws))
            src=entries["temperate-coast"]["plot"];target=entries["rocky-highland"]["plot"]
            body_args=dict(planetId=src["planetId"],operation="archive")
            preview=ok(post(c,mws,LIFE+"/preview",**body_args))
            ok(post(c,mws,LIFE+"/confirm",**body_args,previewToken=preview["previewToken"]))
            status(post(c,mws,SURFACE+"/hydrology-protection",planetId=src["planetId"]),409)
            before=full(mws)
            d=dict(planetId=src["planetId"],operation="delete",destinationByKnowledge={src["knowledgeId"]:target["planetId"]})
            preview=ok(post(c,mws,LIFE+"/preview",**d))
            assert not preview["blocking"],preview
            assert full(mws)==before
            change=preview["migrations"][0]
            assert change["oldPosition"]==dict(x=src["x"],z=src["z"])
            assert change["position"]==dict(x=-60,z=-64),change
            assert change["plotId"]==src["id"] and change["noteId"]==src["noteId"]
            status(post(c,mws,LIFE+"/confirm",**d,previewToken=preview["previewToken"]),422)
            assert full(mws)==before
            result=ok(post(c,mws,LIFE+"/confirm",**d,previewToken=preview["previewToken"],confirmPermanent=True))
            actual=plot_by_id(get(c,mws,SURFACE,planetId=target["planetId"])["plots"],src["id"])
            assert (actual["x"],actual["z"])==(-60,-64)
            for k in ("id","noteId","knowledgeId","stage","status"):
                assert actual[k]==src[k]
            assert note(c,mws,src["noteId"])==entries["temperate-coast"]["original"]
            assert ok(post(c,mws,SURFACE+"/hydrology-protection",planetId=target["planetId"]))["footprints"]==protection["rocky-highland"]["footprints"]
            receipt.append(dict(check="shared-owner migration only explicit new safe position, same formal identity/source",
                migration=change,changeId=result["changeId"]))
    out.write_text(json.dumps({"boundary":"real separate R07 loopback API; no user workspace/provider calls",
        "sourceCommit":OLD,"tests":receipt,"status":"pass"},ensure_ascii=False,indent=2),encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--fixture-dir",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    a=parser.parse_args()
    if a.fixture_dir.exists():
        record=json.loads((a.fixture_dir/"fixture.json").read_text("utf-8"))
    else:
        record=fixture(a.fixture_dir.resolve())
    print("Actual R05 fixture ready:",record["workspace"],flush=True)
    if a.output:
        if a.output.exists():raise FileExistsError(a.output)
        case(record,a.output.resolve())
        print("R07 isolated API checks passed:",a.output,flush=True)

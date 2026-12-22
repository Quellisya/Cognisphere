"""Verify traceability and evidence from the repository root or any directory."""
import json
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent


def read(path):
    return (root / path).read_text(encoding="utf-8-sig")


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def expand(value):
    values = set()
    for token in value.split():
        lo, hi = map(int, (token.split("-") + [token])[:2])
        require(lo <= hi, token)
        values.update(range(lo, hi + 1))
    return values


def sources(path, prefix):
    pairs = re.findall(r"^(?!Q156 )(?:- )?" + prefix + r"(\d+) (.+)$", read(path), re.M)
    return {int(i): label for i, label in pairs}


ids = json.loads(read("issues.json"))
qs = sources("../product/decisions.md", "Q")
rs = sources("DECISIONS.md", "R")
require(set(qs) == set(range(1, 156)), "Q1–155")
require(set(range(61)) - {1,17,24,30,36,40,44,49,57} <= rs.keys(), "missing revision")
rows = {}
for line in read("tickets.psv").splitlines():
    key, gate, deps, title, q, r, old, action, result = line.split("|")
    prev = [] if deps == "-" else deps.split()
    require(key not in rows and set(prev) <= rows.keys(), key + " dependencies")
    require(all([title, q, r, old, action, result]), key + " fields")
    rows[key] = (gate, prev, title, expand(q), expand(r), expand(old), action, result)

require(ids.keys() == rows.keys() | {"SPEC"} and len(set(ids.values())) == len(ids), "issue IDs")
require("G5" in rows and len(rows) >= 32, "missing tickets")


def ancestors(key):
    return {d for p in rows[key][1] for d in ({p} | ancestors(p))}


def link(k):
    return f"[{k} #{ids[k]}](https://github.com/Quellisya/Cognisphere/issues/{ids[k]})"


matrix = ["# 需求与验收矩阵", "", "由 tickets.psv 和 issues.json 生成。变更后运行 python docs/v2r/check.py --render。每行的实测状态与证据见[进度](PROGRESS.md)。", "",
          "工单|阶段|前置|操作|预期与否决条件", "---|---|---|---|---"]
for k, (g, deps, title, q, r, old, action, result) in rows.items():
    require(q <= qs.keys() and r <= rs.keys() and old <= set(range(58,82)), k + " sources")
    require(k == "G"+g or k in ancestors("G"+g), k + " bypasses gate")
    require(g == "0" or "G"+str(int(g)-1) in ancestors(k), k + " bypasses previous gate")
    matrix.append(f"{link(k)} {title}|G{g}|{' '.join(deps) or '无'}|{action}|{result}")

for name, prefix, items, pos in [("原始决策","Q",qs,3), ("批准修订","R",rs,4),
                                 ("旧工单去向","#",dict.fromkeys(range(58,82),"保留历史，停止派工"),5)]:
    matrix += ["", "## "+name, "", "来源|执行工单与阶段|口径", "---|---|---"]
    for i, label in items.items():
        targets = [f"{link(k)} G{row[0]}" for k,row in rows.items() if i in row[pos]]
        require(targets, prefix + str(i) + " unmapped")
        note = "按修订执行" if prefix=="R" else "继承"
        if prefix=="#":
            note = "替代" if i != 74 else "三人试用移至 G5"
        if prefix=="Q":
            note = {2:"Q19 用户创建",4:"R4–6 完整 3D",26:"R18–23 分级授权",62:"R38 范围内自动调整",
                    77:"R12 核验后结算",88:"R12 建设中",135:"Q147"}.get(i,note)
        matrix.append(f"{prefix}{i} {label}|{'、'.join(targets)}|{note}")
expected = "\n".join(matrix)+"\n"
if "--render" in sys.argv:
    (root/"REQUIREMENTS_MATRIX.md").write_text(expected, encoding="utf8")
require(read("REQUIREMENTS_MATRIX.md")==expected, "stale matrix")
states = re.findall(r"^\|([A-G]\d+)\|([^|]+)\|", read("PROGRESS.md"), re.M)
require(len(states)==len(rows) and dict(states).keys()==rows.keys(), "missing status")
for k, status in states:
    require(status in {"未开始","进行中","阻塞","失败","待复核","通过"}, k+" status")
    if status in {"未开始","阻塞","失败"}:
        continue
    require(all(dict(states)[d]=="通过" for d in rows[k][1]), k+" blocked")
    if status!="通过":
        continue
    folder = root/"evidence"/k
    files = {p.name.removesuffix(".ref") for p in folder.glob("*") if p.is_file() and p.stat().st_size}
    needed = {"report.md","review.md"}
    if k in {"G0","G1","G3","G5"}:
        needed.add("owner.md")
    if k=="G5":
        needed.update(f"tester-{i}.md" for i in range(1,4))
    media = (".mp4",".webm",".mov")
    if k in {"G2","G4"}:
        needed.add("browser.log")
    else:
        media += (".png",".jpg",".webp")
    require(needed <= files and any(f.endswith(media) for f in files), k+" missing evidence")
for doc in root.glob("*.md"):
    for path in re.findall(r"\]\(([^)#]+)\)", read(doc)):
        require("://" in path or (root/path).exists(), str(doc)+" missing "+path)
print(f"{len(qs)} decisions, {len(rs)} revisions, {len(rows)} tickets, {sum(len(r[1]) for r in rows.values())} edges, {sum(s=='通过' for _,s in states)} passed")

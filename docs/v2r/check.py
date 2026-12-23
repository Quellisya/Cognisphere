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


# T records supplement existing tickets; they never add a gate or change blockers.
tech_doc = read("TOOL_SKILL_REVIEW.md")
tech_pattern = r"^## 已确认 · 技术决策 (T\d{2})\n\n\*\*([^*\n]+)\*\*$"
tech = re.findall(tech_pattern, tech_doc, re.M)
expected_t = [f"T{i:02d}" for i in range(1, 11)]
require([key for key, _ in tech] == expected_t, "T01–T10 source or duplicate")
for key in expected_t:
    require(tech_doc.count(f'<a id="{key.lower()}"></a>') == 1, key + " decision anchor")
cases = re.findall(r"^\| (AT\d{2}) / (T\d{2}) · ([^|\n]+) \| ([^|\n]+) \| ([^|\n]+) \|$",
                   read("ACCEPTANCE.md"), re.M)
require([(case, key) for case, key, *_ in cases] == [("A"+k,k) for k in expected_t],
        "AT01–AT10 one scenario per T decision")
tech_rows = {}
for line in read("tool_skill_tickets.psv").splitlines():
    fields = line.split("|")
    require(len(fields) == 4 and all(x.strip() for x in fields), "tool/skill ticket fields")
    key, decision_ids, action, result = fields
    ds = decision_ids.split()
    require(key in rows and key not in tech_rows, key + " unknown/duplicate T ticket")
    require(ds and ds == sorted(set(ds)) and set(ds) <= set(expected_t), key + " T IDs")
    tech_rows[key] = (ds, action, result)
require({t for ds, _, _ in tech_rows.values() for t in ds} == set(expected_t),
        "unmapped tool/skill decision")
require("G2" in tech_rows and tech_rows["G2"][0] == expected_t, "G2 contracts for T01–T10")
require("G3" in tech_rows and {"T03","T07","T10"} <= set(tech_rows["G3"][0]),
        "G3 real workspace, delta and recovery")
for t in expected_t:
    require(any(t in ts and not k.startswith("G") for k,(ts,_,_) in tech_rows.items()),
            t + " needs delivery ownership, not just a gate")

matrix = ["# 需求与验收矩阵", "", "由 tickets.psv（交付与前置）、issues.json（工单链接）及 tool_skill_tickets.psv（T 验收增量）等来源生成。变更后运行 python docs/v2r/check.py --render。每行的实测状态与证据见[进度](PROGRESS.md)。", "",
          "工单|阶段|前置|操作|预期与否决条件", "---|---|---|---|---"]
for k, (g, deps, title, q, r, old, action, result) in rows.items():
    require(q <= qs.keys() and r <= rs.keys() and old <= set(range(58,82)), k + " sources")
    require(k == "G"+g or k in ancestors("G"+g), k + " bypasses gate")
    require(g == "0" or "G"+str(int(g)-1) in ancestors(k), k + " bypasses previous gate")
    if k in tech_rows:
        tags, extra_action, extra_result = tech_rows[k]
        label = "、".join(tags)
        action += f"；技术 {label}：{extra_action}"
        result += f"；技术增量：{extra_result}"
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
art = re.findall(r"^- M(\d+) (.+?) \| (.+)$", read("ART_DECISIONS.md"), re.M)
require([int(i) for i, _, _ in art] == list(range(1,31)), "M1–30")
matrix += ["", "## G0 美术决定", "", "来源|执行工单|证据目录", "---|---|---"]
for i, label, keys in art:
    targets = keys.split()
    require(targets and all(k in rows and rows[k][0]=="0" for k in targets), "M"+i)
    matrix.append(f"M{i} {label}|{'、'.join(map(link,targets))}|"+ "、".join("evidence/"+k for k in targets))
require({"A1", "A4"} <= ancestors("A5") and "A10" in ancestors("A2"), "G0 prerequisites")
# JR is the joint interview, not the earlier Q namespace. The reviewed table is
# the single source of ticket groups, issue numbers and acceptance counterexamples.
joint_doc = read("JOURNEY_REVIEW.md")
joint = re.findall(r"^## 已确认 · 联合访谈 Q(\d+)[ \t]*\n\s*([^\n]+)", joint_doc, re.M)
require([int(n) for n, _ in joint] == list(range(31, 104)), "JR31–103 source headings")
trace = {}
for span, group, observable in re.findall(
        r"^\| (\d+(?:[–-]\d+)?) \| ([^|]+) \| ([^|]+) \|$", read("JOINT_REVIEW_SYNC.md"), re.M):
    targets = []
    for lane, first, end_lane, last, issue, end_issue in re.findall(
            r"([A-G])(\d+)(?:[–-]([A-G])(\d+))? #(\d+)(?:[–-](\d+))?", group):
        first, last = int(first), int(last or first)
        require(last >= first and (not end_lane or end_lane == lane), "JR ticket range: " + group)
        require(int(end_issue or issue) - int(issue) == last - first, "JR issue range: " + group)
        for off, k in enumerate(range(first, last+1)):
            key = lane + str(k)
            require(key in rows and ids[key] == int(issue)+off and key not in targets, "JR issue link: " + key)
            targets.append(key)
    require(targets and observable.strip(), "JR empty mapping: " + span)
    for n in expand(span.replace("–", "-")):
        require(n not in trace, "duplicate JR" + str(n))
        trace[n] = (targets, observable.strip())
require(set(trace) == set(range(31, 104)), "JR31–103 ticket coverage")
matrix += ["", "## 联合旅程决策 JR31–JR103", "",
           "JR 与原始 Q 独立编号；设计确认不等于运行验收。映射来源：[联合对照](JOINT_REVIEW_SYNC.md)。", "",
           "联合决策与原文|执行工单与关口|可观察结果或反例", "---|---|---"]
for n, decision in joint:
    keys, observable = trace[int(n)]
    matrix.append(f"[JR{n}](JOURNEY_REVIEW.md#已确认--联合访谈-q{n}) {decision.split('。')[0]}|"
                  + "、".join(f"{link(k)} G{rows[k][0]}" for k in keys) + "|" + observable)
matrix += ["", "## 原生工具与 Skill：技术决策 T01–T10", "",
           "独立于 Q/R/M/JR；下表是规划与待实测项，关口、数量及放行人不变。"
           "来源：[执行规格](TOOL_SKILL_REVIEW.md)、[逐单技术增量](tool_skill_tickets.psv)、[验收场景](ACCEPTANCE.md)。",
           "", "已确认决策|负责工单及阶段|对应验收（待执行）", "---|---|---"]
case_title = {k: name for _,k,name,_,_ in cases}
for t, title in tech:
    assigned = [f"{link(k)} G{r[0]}" for k,r in rows.items() if k in tech_rows and t in tech_rows[k][0]]
    matrix.append(f"[{t}](TOOL_SKILL_REVIEW.md#{t.lower()}) {title}|"
                  + "、".join(assigned) + f"|A{t} {case_title[t]}")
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
    if k=="G0":
        needed.add("shots.md")
        shots = read("evidence/G0/shots.md") if (folder/"shots.md").is_file() else ""
        require(all(re.search(rf"^V{i:02}[ \t]+\S+[ \t]+\S+[ \t]+\S+", shots, re.M) for i in range(1,13)), "G0 V01–12")
    if k in {"G2","G4"}:
        needed.add("browser.log")
    elif k!="G0":
        media += (".png",".jpg",".webp")
    require(needed <= files and (any(f.endswith(media) for f in files) or (k=="A3" and "references.md" in files)), k+" missing evidence")
for doc in root.glob("*.md"):
    for path in re.findall(r"\]\(([^)#]+)\)", read(doc)):
        require("://" in path or (root/path).exists(), str(doc)+" missing "+path)
print(f"{len(qs)} decisions, {len(rs)} revisions, {len(joint)} joint decisions, {len(art)} art decisions, {len(tech)} technical decisions, {len(cases)} technical acceptance scenarios, {len(tech_rows)} technical ticket supplements, {len(rows)} tickets, {sum(len(r[1]) for r in rows.values())} edges, {sum(s=='通过' for _,s in states)} passed")

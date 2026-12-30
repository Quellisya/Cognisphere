"""Workspace lookup. Results stay local and are never model context."""
import re
import json
from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import text

import notes
import verification


def search(query, sky, db, root, state, *, allowed_notes=None, allowed_bodies=None):
    bodies = {b["id"]: b for b in sky}
    names = {uid: b["name"] for uid, b in bodies.items() if allowed_bodies is None or uid in allowed_bodies}
    folder = root / "knowledge"
    if folder.resolve() != folder:
        raise HTTPException(409)
    nodes = notes.scan(folder)
    aliases = state["aliases"]
    excluded = {aliases.get(k, k) for k, (path, _) in nodes.items()
                if "严格本地" in path.relative_to(folder).parts}
    names.update({k: n["body"] for k, (_, n) in nodes.items()
                  if aliases.get(k,k) not in excluded and (allowed_notes is None or aliases.get(k,k) in allowed_notes)})
    q = re.sub(r"^(请)?(帮我)?(查找|查询|搜索|检索|找一下|找|查一下|查)", "", query.strip()).strip(" ？?。").casefold()
    hits = {}

    def match(uid, value, reason):
        s = value.casefold().strip()
        if not s or not q:
            return
        score = 0 if s == q else 1 if q in s else 2 if len(s) >= 2 and s in q else None
        if score is not None:
            hits[uid] = min(hits.get(uid, (99,)), (score, -len(s) if score == 2 else len(s), reason))

    details = defaultdict(list)
    for key, name in names.items():
        uid = aliases.get(key, key)
        match(uid, key, "ID")
        match(uid, name, "别名" if uid != key else "名称或正文")
        if uid != key:
            details[uid].append(("别名", key))
        if key in nodes:
            match(uid, name.split("\n", 1)[0], "标题")
            match(uid, nodes[key][1]["source"], "来源")

    for edge in state["links"]:
        a, b = edge["node"], edge["target"]
        if a in names and b in names:
            desc = f'{edge["kind"]} [{edge["id"]}]'
            details[a].append((desc + " →", b))
            details[b].append((desc + " ←", a))
    tasks = defaultdict(list)
    if db.dialect.has_table(db, "cognitive_tasks"):
        for tid, raw in db.execute(text("SELECT id,snapshot FROM cognitive_tasks ORDER BY rowid DESC")):
            task = json.loads(raw)
            key = task.get("body_id")
            uid = aliases.get(key, key)
            if uid in names:
                for value in (tid, task["scope"], task["evidence"]):
                    match(uid, value, "学习证据")
                tasks[uid].append((tid, task["scope"]))

    def label(uid):
        name = names.get(uid, "未知")
        return f"{name[:100]}{'…（裁剪）' if len(name)>100 else ''} [{uid}]"

    results = []
    for uid in sorted(hits, key=lambda key: (hits[key], key))[:10]:
        lines = [label(uid) + " · " + hits[uid][-1]]
        for desc, target in [("", uid)] + details[uid][:8]:
            if desc:
                lines.append(desc + " " + label(target))
            parent = bodies.get(target, {}).get("parent")
            for _ in range(8):
                if not parent:
                    break
                if parent not in names:break
                lines.append("上级 " + label(parent))
                parent = bodies.get(parent, {}).get("parent")
            if parent:
                lines.append("父链已裁剪")
        if len(details[uid]) > 8:
            lines.append(f"裁剪 {len(details[uid])-8} 条关联")
        for tid, scope in tasks[uid][:3]:
            history = verification.load(db,tid,readonly=True)["history"]
            status = "最近核验通过" if history and history[-1].get("passed") else "掌握未知"
            lines.append(f"学习任务 [{tid}] {scope[:80]} · {status}")
        if len(tasks[uid]) > 3:
            lines.append(f"裁剪 {len(tasks[uid])-3} 条学习任务")
        if not tasks[uid]:
            lines.append("无学习证据，掌握未知")
        results.append(dict(id=uid, text="\n".join(lines)))
    omitted = len(hits) - len(results)
    header = (f"本次参考了什么 · 当前工作区 {len(names)} 项，仅本地检索，排除严格本地资料及其别名、其他工作区和附件。"
              f"按精确、包含、问题提及排序，裁剪 {omitted} 项。")
    answer = "\n".join([header] + [r["text"] for r in results]) if results else header + "未找到，信息未知。"
    return dict(answer=answer, results=results, omitted=omitted)

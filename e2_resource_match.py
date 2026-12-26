"""Deterministic E2 resource matching from already-authorized learning metadata.

The server supplies a knowledge title and optionally a scoped goal, unresolved
assessment labels, and effective formal prerequisite projections. This module
has no access to notes, databases, provider APIs, network, or time.
"""
import re
import unicodedata
from collections.abc import Mapping
from itertools import islice

from e2_resource_catalog import CATALOG, CATALOG_BY_ID  # replay stable resource IDs


# The aliases are deliberately narrow. A fuzzy substring in arbitrary English
# text (e.g. "cache" in "cached", "list" in "realistic") is not a match.
_TOPICS = {
    "csapp": ("CS:APP", ("csapp", "cs:app", "计算机系统基础", "深入理解计算机系统", "计算机系统")),
    "memory-hierarchy": ("存储层次", ("存储层次", "存储器层次", "memory hierarchy", "memory mountain", "存储山")),
    "cache": ("高速缓存", ("高速缓存", "缓存局部性", "缓存格阵", "缓存映射", "缓存原理", "缓存命中", "缓存行", "缓存缺失", "cache", "cache lab")),
    "locality": ("缓存局部性", ("空间局部性", "时间局部性", "缓存局部性", "局部性", "访存步长", "spatial locality", "temporal locality", "locality", "memory stride")),
    "cache-address": ("缓存地址划分", ("缓存地址", "缓存映射", "直接映射", "组相联", "块内偏移", "组索引", "cache address", "cache line mapping", "cache mapping", "direct-mapped cache", "set associative")),
    "cache-simulator": ("缓存模拟", ("缓存模拟", "cache simulator", "csim", "cache trace")),
    "transpose": ("分块矩阵转置", ("分块转置", "分块矩阵转置", "矩阵转置", "matrix transpose", "matrix transposition", "transpose blocking")),
    "matrix-multiply": ("矩阵乘法访存", ("矩阵乘法", "分块矩阵乘", "matrix multiply", "matrix multiplication")),
    "virtual-memory": ("虚拟内存", ("虚拟内存", "虚拟存储", "地址翻译", "地址转换", "virtual memory", "address translation", "tlb", "页表")),
    "page-table": ("页表", ("页表", "页号", "页内偏移", "page table", "page translation")),
    "c-arrays": ("C 数组索引", ("c 数组", "c语言数组", "c 语言数组", "数组索引", "数组寻址", "数组下标", "行优先", "二维数组", "c array", "c arrays", "array indexing", "row-major")),
    "c-pointers": ("C 指针", ("c 指针", "c语言指针", "指针运算", "指针偏移", "pointer arithmetic", "c pointer")),
    "tensorflow": ("TensorFlow", ("tensorflow", "tensor flow", "tf.keras", "keras", "tf.data")),
    "image-classification": ("图像分类", ("图像分类", "图片分类", "视觉分类", "image classification")),
    "image-input": ("图像数据与标签", ("图像加载", "图像输入", "图像预处理", "图像数据", "图像标签", "目录标签", "数据与标签", "数据标签", "data/label pipeline", "image dataset", "image data", "image preprocessing", "image_dataset_from_directory")),
    "validation": ("训练和验证划分", ("验证划分", "验证集划分", "验证拆分", "验证切分", "训练集", "验证集", "训练验证", "训练 验证", "数据泄漏", "validation split", "train validation split", "training validation split", "validation set", "training set", "data leakage", "validation_split")),
    "overfitting": ("过拟合诊断", ("过拟合", "欠拟合", "泛化诊断", "训练验证曲线", "overfitting", "underfitting")),
    "cnn": ("卷积神经网络", ("cnn", "卷积神经网络", "卷积网络", "convolutional neural network")),
    "dataset-pipeline": ("数据输入流水线", ("数据流水线", "数据管道", "输入流水线", "数据迭代", "tf.data", "dataset pipeline", "input pipeline", "data pipeline", "data/label pipeline")),
    "python": ("Python", ("python", "python3")),
    "python-basics": ("Python 基础", ("python 基础", "python基础", "基础python", "基础 python", "python 入门", "python入门", "python basics", "python fundamentals")),
    "python-lists": ("Python 列表", ("python 列表", "python列表", "python list", "python lists", "列表操作", "列表方法", "list comprehension", "列表推导")),
    "javascript": ("JavaScript", ("javascript", "java script", "js")),
    "js-iterations": ("JavaScript 循环与迭代", ("javascript 循环", "javascript循环", "js 循环", "js循环", "循环与迭代", "loops and iteration", "javascript loop", "javascript loops", "js loop")),
}
_BROAD = frozenset({"csapp", "tensorflow", "python", "javascript"})
_FAMILIES = {
    "systems": frozenset({
        "csapp", "memory-hierarchy", "cache", "locality", "cache-address", "cache-simulator",
        "transpose", "matrix-multiply", "virtual-memory", "page-table", "c-arrays", "c-pointers",
    }),
    "ml": frozenset({
        "tensorflow", "image-classification", "image-input", "validation",
        "overfitting", "cnn", "dataset-pipeline",
    }),
    "python": frozenset({"python", "python-basics", "python-lists"}),
    "javascript": frozenset({"javascript", "js-iterations"}),
}
_PURPOSES = {
    "exam": "备考",
    "practice": "项目实践",
    "knowledge": "理解知识",
    "ability": "能力练习",
    "explore": "探索",
}
_PURPOSE_ALIASES = {
    "exam": ("exam", "final review", "备考", "考试", "期末", "期中", "应试"),
    "practice": ("practice", "project", "实践", "实作", "实战", "项目"),
    "knowledge": ("knowledge", "知识", "理解知识"),
    "ability": ("ability", "能力", "练习"),
    "explore": ("explore", "探索", "拓展"),
}
_FILTERS = {
    "language": {"zh", "en"},
    "fee": {"free", "paid", "mixed"},
    "difficulty": {"beginner", "intermediate", "advanced"},
    "prerequisite": {"none", "ready", "gap", "unknown"},
}
_LINK_STATUS = {"verified", "pending", "not-met", "unknown"}
_UNEVALUATED = {"pending", "not-met"}


def _normalize(value):
    if not isinstance(value, str):
        return ""
    value = unicodedata.normalize("NFKC", value[:600]).casefold()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in value).split())


def _pattern(alias):
    normalized = _normalize(alias)
    first, last = normalized[0], normalized[-1]
    return re.compile(
        (r"(?<![a-z0-9])" if first.isascii() else "")
        + re.escape(normalized)
        + (r"(?![a-z0-9])" if last.isascii() else "")
    )


_TOPIC_PATTERNS = {topic: tuple(map(_pattern, aliases)) for topic, (_, aliases) in _TOPICS.items()}
_PURPOSE_PATTERNS = {purpose: tuple(map(_pattern, aliases)) for purpose, aliases in _PURPOSE_ALIASES.items()}


def _words(value, patterns):
    normalized = _normalize(value)
    return frozenset(key for key, regexes in patterns.items()
                     if any(regex.search(normalized) for regex in regexes))


def _topics(value):
    return _words(value, _TOPIC_PATTERNS)


def _families(topics):
    return frozenset(family for family, names in _FAMILIES.items() if names & topics)


def _bounded(values, maximum):
    if isinstance(values, str):
        return (values,)
    if values is None or isinstance(values, (bytes, Mapping)):
        return ()
    try:
        return islice(iter(values), maximum)
    except TypeError:
        return ()


def _actual_prerequisites(prerequisites):
    # The domain layer has selected only effective formal dependency relations
    # and the current user-visible knowledge records. Reject an explicit contrary
    # marker rather than accidentally using a candidate as authority.
    selected = {}
    conflict = set()
    for row in _bounded(prerequisites, 128):
        if not isinstance(row, Mapping):
            continue
        relation = row.get("relationStatus")
        if (any(row.get(k) is False for k in ("active", "visible", "confirmed", "effective"))
                or row.get("candidate") is True
                or (relation is not None and relation not in ("confirmed", "formal"))):
            continue
        uid, title, status = row.get("knowledgeId"), row.get("title"), row.get("status")
        if (not isinstance(uid, str) or not uid.strip() or len(uid) > 180
                or not isinstance(title, str) or not title.strip() or len(title) > 500
                or not isinstance(status, str) or status not in _LINK_STATUS):
            continue
        entry = {"knowledgeId": uid, "title": title, "status": status}
        if uid in selected and selected[uid] != entry:
            conflict.add(uid)
        selected.setdefault(uid, entry)
    return [(entry, _topics(entry["title"])) for uid, entry in sorted(selected.items()) if uid not in conflict]


def _prerequisite_state(item, actual):
    needed = set(item["prerequisiteTopics"])
    if not needed:
        return "none", []
    matched = [(entry, topics & needed) for entry, topics in actual if topics & needed]
    rows = [dict(entry) for entry, _ in matched]
    if any(entry["status"] in _UNEVALUATED for entry in rows):
        return "gap", rows
    proven = set().union(*(hit for entry, hit in matched if entry["status"] == "verified"))
    if needed <= proven and all(entry["status"] == "verified" for entry in rows):
        return "ready", rows
    return "unknown", rows


def _explain(item, direct, gap, bridge, goal, purposes):
    explanation = []
    for lead, matches in (
        ("当前知识点涉及", direct),
        ("当前核验待补项涉及", gap),
        ("当前正式前置有待核验项", bridge),
        ("当前目标范围涉及", goal if not (direct or gap or bridge) else ()),
    ):
        if matches:
            # Explain using fixed topic labels, never re-emit raw gap/target text.
            specific = set(matches) - _BROAD
            selected = sorted(specific or matches)[:2]
            explanation.append(lead + "「" + "、".join(_TOPICS[topic][0] for topic in selected) + "」")
    matched_purposes = purposes & set(item["purposeTags"])
    if matched_purposes:
        explanation.append("适合作为" + "／".join(_PURPOSES[p] for p in sorted(matched_purposes)) + "参考")
    return "；".join(explanation) + "。" + item["description"]


def recommend(*, knowledge_title, goal_title="", goal_purpose="", gap_labels=(),
              prerequisites=(), language=None, fee=None, difficulty=None,
              prerequisite=None, limit=12):
    """Return best bounded matches; unknown/free-text not used as evidence.

    The language/fee/difficulty filters compare exact catalog metadata.
    Prerequisite state is relative to relevant scoped records; a missing relation
    is unknown, and a link opens no assessment or network request here.
    """
    if prerequisite == "met":
        prerequisite = "ready"
    filters = dict(language=language, fee=fee, difficulty=difficulty, prerequisite=prerequisite)
    if any(value is not None and (not isinstance(value, str) or value not in _FILTERS[key])
           for key, value in filters.items()):
        return []
    if type(limit) is not int or limit <= 0:
        return []

    target = _topics(knowledge_title)
    target_specific = target - _BROAD
    goal = _topics(goal_title)
    # Don't infer an intent from the title if the goal has explicitly set one.
    purposes = _words(goal_purpose, _PURPOSE_PATTERNS) or _words(goal_title, _PURPOSE_PATTERNS)
    gaps = frozenset(topic for label in _bounded(gap_labels, 64) for topic in _topics(label)) - _BROAD
    actual = _actual_prerequisites(prerequisites)
    missing = frozenset(topic for entry, topics in actual if entry["status"] in _UNEVALUATED for topic in topics) - _BROAD
    target_families = _families(target)

    matches = []
    for item in CATALOG:
        if any(filters[k] is not None and item[k] != filters[k] for k in ("language", "fee", "difficulty")):
            continue
        subjects = set(item["subjects"])
        direct = subjects & (target_specific or target)
        bridge = subjects & missing
        # Unrelated goal/gap vocabulary never overrides a concrete selected node.
        consistent = not target_families or bool(target_families & _families(subjects))
        gap = (subjects & gaps) if consistent else set()
        goal_match = (subjects & goal) if consistent else set()
        if not (direct or gap or bridge):
            # Goal-only retrieval is useful only when no separate knowledge title
            # was supplied. An unrelated/unknown selected title must stay empty.
            if _normalize(knowledge_title) or not goal_match:
                continue
        match_state, rows = _prerequisite_state(item, actual)
        if prerequisite is not None and match_state != prerequisite:
            continue
        score = (10 * len(direct) + 12 * len(gap) + 11 * len(bridge)
                 + 3 * len(goal_match - _BROAD) + len(goal_match & _BROAD)
                 + 5 * len(purposes & set(item["purposeTags"])))
        public = {key: item[key] for key in (
            "resourceId", "title", "publisher", "site", "chapter", "url",
            "language", "fee", "difficulty", "prerequisiteText",
        )}
        public.update(
            purposeTags=list(item["purposeTags"]), subjects=list(item["subjects"]),
            prerequisiteState=match_state, prerequisites=rows,
            recommendationReason=_explain(item, direct, gap, bridge, goal_match, purposes),
        )
        matches.append((-score, item["resourceId"], public))
    return [item for _, _, item in sorted(matches, key=lambda row: row[:2])[:min(limit, 24)]]


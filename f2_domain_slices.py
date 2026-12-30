"""Immutable owner-local field-limited domain slices of fenced E5 and C3 projections.

Reconcile the complete authoritative input every generation; rebuild buckets only for
changed memberships/fields/edges. No claim of incremental Markdown/SQLite capture.
"""
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from fastapi import HTTPException
import library_api as library
import surface_layout as surface

MAX_SCOPES = 2048
MAX_REFS = 100_000
NODE_PAGE, EDGE_PAGE = 64, 32


class ScopeLimit(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Bucket:
    nodes: tuple
    lookup: object
    edges: tuple
    stages: tuple
    uncertain: int
    plots: int


def bucket(nodes, edges):
    # Stable identity, not title sort: same-name nodes are never collapsed.
    ns = tuple(sorted(nodes))
    es = tuple(sorted(edges))
    count = [0]*5
    uncertain = plots = 0
    for uid, title, plot, planet, stage, state in ns:
        if state in ("source-missing", "needs-evidence"):
            uncertain += 1
        else:
            if type(stage) is not int or not 0 <= stage <= 4:
                raise ScopeLimit("unknown stage")
            count[stage] += 1
        plots += plot is not None
    return Bucket(ns, MappingProxyType({n[0]:n for n in ns}), es, tuple(count), uncertain, plots)


@dataclass(frozen=True, slots=True)
class Index:
    inputs: object
    links: object
    scopes: object


def freeze(d):
    return MappingProxyType(d)


def build(sky, rows, edges, old=None):
    # Called inside actual read snapshot; rows have already passed E5, and the
    # edge list has already passed C3's endpoint + effective evidence checks.
    scopes = {sid for sid,b in sky.items() if surface.active_body(sid,sky)
              and (b.get("kind")=="星系" or surface.is_planet(b,sky))}
    if len(scopes)>MAX_SCOPES:
        raise ScopeLimit("scope capacity")
    memberships = {}
    def member(pid):
        if pid not in memberships:
            if pid not in sky or not surface.is_planet(sky[pid],sky) or pid not in scopes:
                raise ScopeLimit("unresolved active planet")
            memberships[pid] = frozenset(library.ancestors(pid,sky)) & scopes
        return memberships[pid]
    inputs, links = {}, {}
    refs = 0
    dirty = set(scopes) if old is None else scopes.difference(old.scopes)
    for uid,r in rows.items():
        primary = member(r["planetId"])
        domain = frozenset().union(*(member(p) for p in r["planetIds"]))
        if not primary <= domain or uid != r["knowledgeId"]:
            raise ScopeLimit("invalid membership")
        # Compare only facts actually used by this DTO. File/policy/DB checks
        # and E5/C3 derivation occurred before this call and again at publish.
        n = (uid,r["title"],r["plotId"],r["planetId"],r["stage"],r["currentState"])
        val = (n,domain,primary)
        prior = old.inputs.get(uid) if old else None
        if val != prior:
            dirty.update(domain)
            if prior: dirty.update(prior[1])
        inputs[uid] = prior if prior == val else val
        refs += len(domain)
        if refs > MAX_REFS:
            raise ScopeLimit("membership capacity")
    if old:
        for uid in old.inputs.keys()-inputs.keys(): dirty.update(old.inputs[uid][1])
    for edge in edges:
        a,b = edge["node"],edge["target"]
        # Do not carry note IDs, raw evidence or out-of-scope endpoint refs.
        if a not in inputs or b not in inputs: continue
        k = edge["id"]
        if k in links: raise ScopeLimit("duplicate formal edge")
        members = inputs[a][1] & inputs[b][1]
        val = ((k,a,b,edge["kind"]),members)
        prior = old.links.get(k) if old else None
        if val != prior:
            dirty.update(members)
            if prior: dirty.update(prior[1])
        links[k] = prior if prior == val else val
        refs += len(members) + 1
        if refs>MAX_REFS: raise ScopeLimit("edge capacity")
    if old:
        for k in old.links.keys()-links.keys(): dirty.update(old.links[k][1])
    dirty.intersection_update(scopes)
    groups = {s:([],[]) for s in dirty}
    if dirty:
        for n,domains,primary in inputs.values():
            for s in domains & dirty:
                # A multi-planet projected node can be shown without disclosing
                # the out-of-scope primary planet or its physical plot id.
                groups[s][0].append(n if s in primary else (*n[:2],None,None,*n[4:]))
        for e,domains in links.values():
            for s in domains & dirty: groups[s][1].append(e)
    next_scopes = {s:bucket(*groups[s]) if s in dirty else old.scopes[s] for s in scopes}
    return Index(freeze(inputs),freeze(links),freeze(next_scopes))


def node(n):
    uid,name,plot,planet,stage,state = n
    return dict(id=uid,name=name,plotId=plot,planetId=planet,projectionOnly=plot is None,
                stage=stage,currentState=state)


def view(index, scope, revision, workspace, profile, as_of, token=None, plot=None):
    if index is None: raise HTTPException(503,"分域摘要不可用")
    if scope not in index.scopes: raise HTTPException(403,"范围不可用")
    if plot is not None: raise HTTPException(422,"分域摘要不支持目标详情")
    obj=index.scopes[scope]
    # No naked authority-derived id embedded in an opaque page cursor; old
    # revisions and tokens from sibling scopes both reject.
    prefix=revision+"."+sha256(scope.encode()).hexdigest()+"."
    idx=0
    if token is not None:
        if len(token)>160 or not token.startswith(prefix): raise HTTPException(409,"分页已失效")
        tail=token[len(prefix):]
        if not tail.isascii() or not tail.isdigit() or len(tail)>7 or str(int(tail))!=tail:
            raise HTTPException(409,"分页无效")
        idx=int(tail)
    np=max(1,(len(obj.nodes)+NODE_PAGE-1)//NODE_PAGE)
    ep=(len(obj.edges)+EDGE_PAGE-1)//EDGE_PAGE
    if idx>=np+ep: raise HTTPException(409,"分页无效")
    if idx<np:
        ns=[node(n) for n in obj.nodes[idx*NODE_PAGE:(idx+1)*NODE_PAGE]]
        es=[];kind="nodes"
    else:
        start=(idx-np)*EDGE_PAGE
        batch=obj.edges[start:start+EDGE_PAGE]
        ns=[node(obj.lookup[k]) for k in sorted({uid for e in batch for uid in e[1:3]})]
        es=[dict(id=i,node=a,target=b,kind=k) for i,a,b,k in batch]
        kind="edges"
    return dict(status="ready",workspaceId=workspace,profileInstanceId=profile,scopeId=scope,
        snapshotRevision=revision,asOf=as_of,
        sections=dict(macro="ready",stageCounts="ready",wallet="unavailable",civilization="unavailable",
                      routes="unavailable",learning="unavailable",mastery="unavailable",plan="unavailable"),
        counts=dict(knowledge=len(obj.nodes),plots=obj.plots,stageCounts=obj.stages,uncertain=obj.uncertain),
        macro=dict(kind=kind,nodes=ns,edges=es,nodeCount=len(obj.nodes),edgeCount=len(obj.edges),
                   nextPageToken=prefix+str(idx+1) if idx+1<np+ep else None))

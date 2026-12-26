"""Independent D2 assertions; intentionally no production calls or fake service.

Actual endpoint/UI adapters will supply canonical records from the frozen
production candidate. This module cannot itself manufacture a pass.
"""
from __future__ import annotations
from collections import deque
from pathlib import Path
from hashlib import sha256
import json

def immutable_fixture_summary(records):
    """Summarize actual indexed rows read from the product, not generated counters."""
    ids=[row["id"] for row in records]
    assert len(ids)==len(set(ids))==10_000,("real graph is not exactly 10,000 distinct records",len(ids),len(set(ids)))
    by_ordinal={row["fixtureOrdinal"]:row["id"] for row in records if "fixtureOrdinal" in row}
    assert all(k in by_ordinal for k in (201,9999)),("fixture real target ID not indexed",len(by_ordinal))
    return {"total":len(ids),"target201":by_ordinal[201],"target9999":by_ordinal[9999],"idSetSha256":sha256("\n".join(sorted(ids)).encode()).hexdigest()}

def inspected_identity_set(indexed_ids, actual_visits, expected_targets, candidates, *, failures=(), skipped=()):
    """Coverage uses actual worker receipts (or actual journal) per visited ID."""
    expected=set(indexed_ids);visited=list(actual_visits);unique=set(visited);failed=set(failures);skipped=set(skipped)
    assert len(visited)==len(unique),("checkpoint revisited committed IDs",len(visited)-len(unique))
    assert unique|failed|skipped==expected and not unique&failed and not unique&skipped and not failed&skipped,("uncovered/overlap",len(expected-unique-failed-skipped),unique&failed,unique&skipped,failed&skipped)
    expected_pair=set(expected_targets)
    candidate_pairs=[{x["id"] if isinstance(x,dict) else x for x in v["endpoints"]} for v in candidates if v.get("endpoints")]
    assert expected_pair in candidate_pairs,("actual 201/9999 cross-domain relation not proposed",len(candidate_pairs))
    return {"visited":len(unique),"failed":len(failed),"skipped":len(skipped),"candidateCount":len(candidates),"targetCoverage":list(expected_targets)}

def pause_stop(before,after):
    """Input snapshots are actual API state and actual per-record job cursor."""
    for key in ("id","cursor","visitedIds","candidateIds","paidCalls"):
        assert before[key]==after[key],("paused/cancelled task changed after acknowledged stop",key)

def expected_directed_dependency_closure(changed, edges):
    """Independent reference calculation, not the product implementation.

    Caller must use actual current explicit directed dependency records. Add
    additional semantic closure edges only after product spec defines them;
    do not silently broaden the scope to the entire graph.
    """
    outgoing={}
    for row in edges:
        outgoing.setdefault(row["sourceId"],set()).add(row["dependentId"])
    seen=set(changed);work=deque(changed)
    while work:
        for target in outgoing.get(work.popleft(),()):
            if target not in seen:seen.add(target);work.append(target)
    return seen

def assert_incremental_exact(changed, edges, actual_ids, full_size=10_000):
    expected=expected_directed_dependency_closure(changed,edges)
    actual=list(actual_ids)
    assert len(actual)==len(set(actual)), "duplicate increment visit"
    assert set(actual)==expected,("dirty closure mismatch",expected-set(actual),set(actual)-expected)
    assert len(actual)<full_size, "ordinary bounded edit triggered entire graph"
    return {"visitedIds":sorted(actual),"count":len(actual)}

def same_suggestion_identity(actual_entry_snapshots):
    """Adapters are expected to use guide, core, star map and restarted API."""
    minimum={"guide","core","starMap","restart"}
    assert minimum<=set(actual_entry_snapshots)
    values=list(actual_entry_snapshots.values())
    ref=values[0]
    assert all(v["id"]==ref["id"] and v["status"]==ref["status"] and v["revision"]==ref["revision"] for v in values)
    return {"suggestionId":ref["id"],"revision":ref["revision"],"status":ref["status"],"entryPoints":sorted(actual_entry_snapshots)}

def exact_source_change(before, after, allowed_tables=()):
    changed={kind:sorted(k for k in before[kind].keys()|after[kind].keys() if before[kind].get(k)!=after[kind].get(k)) for kind in ("tables","files","database")}
    assert set(changed["tables"])<=set(allowed_tables) and not changed["files"] and not changed["database"],("inspection caused unapproved formal write",changed,allowed_tables)
    return changed

def write_result(path:Path,actual_result,*,candidate_digest,source_digests_unchanged):
    assert not path.exists() and source_digests_unchanged
    assert actual_result.get("evidenceFromRealCandidate") is True
    path.write_text(json.dumps({"candidateDigest":candidate_digest,**actual_result},ensure_ascii=False,indent=2),"utf8")


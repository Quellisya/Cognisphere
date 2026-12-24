"""Independent, CPU-only A2 raw frame/cold audit; never launches a browser.

Usage: python -B audit.py recording.json
recording.json holds locked, adaptive, cold, and optional protocol dictionaries.
The verifier establishes internal consistency, never real-world provenance by itself
and never grants creator acceptance.
"""
from __future__ import annotations

import argparse
from collections import deque
from datetime import datetime
import json
import math
import pathlib
import re
import sys

W_H = [2560, 1600]
SCHEMA = "cognisphere-a2-route-v1"
COLD = "cognisphere-a2-cold-v1"
ROUTE = "a2-wet-night-city-flyover-v1"
DURATION = 18000
WAYS = [
    [0, [19, 133, 412], [4, 40, -40]],
    [3300, [90, 142, 271], [24, 43, -62]],
    [6900, [193, 155, 125], [94, 56, -91]],
    [10700, [253, 150, -35], [130, 36, -125]],
    [14500, [70, 149, -250], [19, 53, -66]],
    [18000, [-84, 171, -202], [-19, 49, -11]],
]
POLICY = {
    "minimumDwellMs": 1000, "maxWindowFrames": 32, "minimumWindowFrames": 8,
    "triggerP95MsAbove": 36, "triggerOver33_4Fraction": .25,
}
SOFTWARE_GPU = re.compile(
    r"swiftshader|llvmpipe|softpipe|software raster|microsoft basic render|\bwarp\b", re.I
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def numeric(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def close(actual, expected, name):
    if numeric(expected):
        require(numeric(actual) and abs(actual - expected) <= 1e-7, f"{name}: {actual!r} != {expected!r}")
    else:
        require(actual == expected, f"{name}: {actual!r} != {expected!r}")


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[math.ceil(fraction * len(ordered)) - 1] if ordered else None


def recompute_summary(stamps):
    require(all(numeric(t) for t in stamps), "nonfinite frame timestamp")
    gaps = [end - start for start, end in zip(stamps, stamps[1:])]
    require(all(g > 0 for g in gaps), "nonmonotonic frame timestamp")
    elapsed = stamps[-1] - stamps[0] if stamps else 0
    full_seconds = math.floor(elapsed / 1000)
    slots = [0] * full_seconds
    if stamps:
        for t in stamps:
            second = math.ceil((t - stamps[0]) / 1000) - 1
            if 0 <= second < full_seconds:
                slots[second] += 1
    long_frames = sum(g > 33.4 for g in gaps)
    return {
        "frameCount": len(stamps), "intervalCount": len(gaps), "elapsedMs": elapsed,
        "meanFps": len(gaps)*1000/elapsed if gaps else None,
        "p50Ms": percentile(gaps, .50), "p95Ms": percentile(gaps, .95), "p99Ms": percentile(gaps, .99),
        "maxMs": max(gaps) if gaps else None,
        "over33_4": long_frames, "fractionOver33_4": long_frames/len(gaps) if gaps else None,
        "fullSeconds": full_seconds, "perFullSecond": slots, "minimumFullSecondFps": min(slots) if slots else None,
    }


def require_summary(actual, derived):
    for name, value in derived.items():
        close(actual.get(name), value, name)


def backend_signature(raw):
    require(raw.get("kind") == "webgpu", "route must be actual native WebGPU, not another backend")
    require(raw.get("actualSize") == W_H, "route buffer is not native 2560×1600")
    require(raw.get("context") == "GPUCanvasContext", "no native GPUCanvasContext")
    require(raw.get("device") == "GPUDevice" and raw.get("queue") == "GPUQueue", "no native GPU device/queue")
    require(raw.get("lost") is False and raw.get("errors") == [], "GPU loss/errors")
    first = raw.get("first") or {}
    swap = first.get("swapTexture") or {}
    require(first.get("commandBuffers", 0) > 0 and [swap.get("width"), swap.get("height")] == W_H,
            "native nonempty submit/swap proof missing")
    adapter = raw.get("adapter") or {}
    require(adapter.get("isFallbackAdapter") is not True, "fallback WebGPU adapter")
    hw = " ".join(str(adapter.get(x) or "") for x in ("vendor", "architecture", "device", "description")).strip()
    require(hw and not SOFTWARE_GPU.search(hw), "missing or software WebGPU adapter identity")
    return raw.get("version"), adapter, swap.get("format")


def expected_quality(frames, mode, maximum):
    level, last, prior = 0, 0, None
    history, trace = deque(maxlen=32), []
    for i, frame in enumerate(frames):
        stamp, elapsed = frame["rafMs"], frame["elapsedMs"]
        if prior is not None:
            history.append(stamp - prior)
        prior = stamp
        if mode == "adaptive" and level < maximum and elapsed-last >= 1000 and len(history) >= 8:
            p95, share = percentile(history, .95), sum(x > 33.4 for x in history) / len(history)
            if p95 > 36 and share >= .25:
                trace.append((i, level, level+1, p95, share, len(history)))
                level += 1
                last = elapsed
                history.clear()
        require(frame.get("level") == level, f"unsanctioned quality at frame {i}")
    return trace, level


def render_coordinate(time_ms):
    idx = next(i for i in range(1, len(WAYS)) if time_ms <= WAYS[i][0])
    a, b, c, d = (WAYS[max(0, idx-2)], WAYS[idx-1], WAYS[idx], WAYS[min(len(WAYS)-1, idx+1)])
    u = (time_ms - b[0]) / (c[0] - b[0])
    return [
        .5*(2*y + (-x+z)*u + (2*x-5*y+4*z-w)*u*u + (-x+3*y-3*z+w)*u*u*u)
        for x, y, z, w in zip(a[1], b[1], c[1], d[1])
    ]


def verify_manual_tiers(raw, maximum):
    receipt = raw.get("manualTierInspections")
    if not receipt:
        return {"present": False, "complete": maximum == 0, "timing": False, "levels": []}
    require(receipt.get("timing") is False, "manual tier must not count as timed auto adaptation")
    rows = receipt.get("inspections") or []
    require([r.get("level") for r in rows] == list(range(maximum+1)), "manual tier coverage incomplete")
    require(rows, "no actual tier render")
    reference = rows[0]
    require(reference["quality"]["activeEffects"] == [] and reference["quality"]["rainScale"] == 1,
            "manual highest quality is not the true highest tier")
    observed = reference["observation"]
    expected = render_coordinate(observed["simulationElapsedSec"]*1000)
    require(math.dist(observed["local"], expected) <= .05 and observed["weather"] == "rain"
            and observed["nightFraction"] >= .75 and observed["precipitation"] > 0
            and observed["submittedProbes"] == 10000, "manual tier pose/actual scene mismatch")
    unchanged_draw = ("renderCalls", "triangles", "points", "textureCount", "geometryCount", "programCount")
    verified = []
    for row in rows:
        i, q, draw = row["level"], row["quality"], row["draw"]
        require(row["actualSize"] == W_H and row["observation"] == observed,
                "manual tier altered actual resolution or scene")
        require(q["level"] == i and q["rainReceiptForCurrentLevel"] is True and q["submittedRainForLevel"] == i
                and q["rainVisible"] is True and q["rainSamplesFull"] == reference["quality"]["rainSamplesFull"]
                and q["secondaryShadowsOff"] == [], "manual tier receipt is not current or changed protected shadows")
        require(i <= 1, "unexpected additional tier in current A2 rain-only ladder")
        require(q["activeEffects"] == (["rain-draw-count"] if i == 1 else []),
                "manual tier is not the permitted rain-only effect")
        close(q["rainScale"], .55 if i == 1 else 1, "manual rain scale")
        require(q["rainSamples"] == math.floor(q["rainSamplesFull"]*q["rainScale"]),
                "manual declared rain count differs from physical range")
        require(draw["lines"] - reference["draw"]["lines"] == q["rainSamples"] - reference["quality"]["rainSamples"],
                "manual real renderer line count does not match rain reduction")
        require(all(draw.get(k) == reference["draw"].get(k) for k in unchanged_draw),
                "manual protected renderer workload changed")
        verified.append({
            "level": i, "rainSamples": q["rainSamples"], "actualRenderLines": draw["lines"],
            "triangles": draw["triangles"], "textureCount": draw["textureCount"], "actualSize": row["actualSize"],
        })
    return {"present": True, "complete": True, "timing": False, "levels": verified, "actualCamera": observed["local"]}


def verify_route(raw, mode):
    require(raw.get("schema") == SCHEMA and raw.get("mode") == mode and raw.get("error") is None,
            f"{mode}: capture not finished or schema mismatch: {raw.get('error')}")
    require(raw.get("route") == {"id": ROUTE, "durationMs":DURATION, "waypoints": WAYS},
            f"{mode}: fixed fixture route changed")
    require(raw.get("qualityPolicy") == POLICY, f"{mode}: changed adaptive threshold")
    before, after = raw["backend"], raw["backendAfter"]
    base_gpu = backend_signature(before)
    require(base_gpu == backend_signature(after), f"{mode}: backend switched during timing")
    frames = raw["frames"]
    require(2 <= len(frames) <= 8192, f"{mode}: bad raw frame count")
    derived = recompute_summary([f["rafMs"] for f in frames])
    require(derived["elapsedMs"] >= DURATION, f"{mode}: route incomplete")
    require(after.get("frames", 0) - before.get("frames", 0) == len(frames),
            f"{mode}: emitted callback count and actual GPU draw count differ")
    require_summary(raw["stats"], derived)
    for i, f in enumerate(frames):
        begin, end, stamp = f.get("drawStartMs"), f.get("drawEndMs"), f["rafMs"]
        require(numeric(begin) and numeric(end) and end >= begin and begin >= stamp-8,
                f"{mode}: invalid CPU draw clock at {i}")
        elapsed = stamp - frames[0]["rafMs"]
        close(f.get("elapsedMs"), elapsed, f"{mode} elapsed {i}")
        close(f.get("poseTimeMs"), min(DURATION, elapsed), f"{mode} pose time {i}")
    require(numeric(raw.get("gpuDrainMs")) and raw["gpuDrainMs"] >= 0, f"{mode}: no GPU drain sense")
    require(raw["fixture"] == raw["fixtureAfter"] and isinstance(raw["fixture"], dict),
            f"{mode}: fixed scene, quality protection, or fixture changed")
    require(raw["qualityAtStart"].get("level") == 0, f"{mode}: initial quality is not highest")
    cap = raw["qualityAtStart"].get("maxLevel")
    require(isinstance(cap, int) and cap >= 0, f"{mode}: no actual quality capability receipt")
    calculated, quality_level = expected_quality(frames, mode, cap)
    actual = raw["qualityTransitions"]
    require(raw["qualityAtEnd"].get("level") == quality_level and len(actual) == len(calculated),
            f"{mode}: missing or invented transition")
    effects = []
    for item, (index, frm, to, p95, fraction, count) in zip(actual, calculated):
        require((item["frameIndex"], item["from"], item["to"]) == (index, frm, to),
                f"{mode}: quality changed at different timestamps than raw trigger")
        close(item["atRafMs"], frames[index]["rafMs"], "quality rAF")
        close(item["elapsedMs"], frames[index]["elapsedMs"], "quality elapsed")
        close(item["trigger"]["p95Ms"], p95, "quality p95")
        close(item["trigger"]["fractionOver33_4"], fraction, "quality slow ratio")
        require(item["trigger"]["sampleCount"] == count, "quality window count")
        proof = item["after"]
        active = set(proof.get("activeEffects", []))
        require(active <= {"rain-draw-count", "secondary-shadow-casters"}, "changed protected feature")
        require(proof.get("level") == to, "quality state display differs from renderer receipt")
        if "rain-draw-count" in active:
            require(proof["rainVisible"] and 0 < proof["rainSamples"] < proof["rainSamplesFull"],
                    "claimed less rain without actual reduced draw")
        if "secondary-shadow-casters" in active:
            require(proof.get("secondaryShadowsOff"), "claimed less shadow without actual changed casting")
        newly_effective = sorted(active - set(item["before"].get("activeEffects", [])))
        effects.append({"level": to, "actualNewEffects": newly_effective, "atMs": item["elapsedMs"]})
    observed_weather, observed_coords, submitted_counts, visible_counts = [], 0, [], []
    previous_index = -1
    for item in raw.get("observations", []):
        index = item.get("frameIndex")
        require(isinstance(index, int) and previous_index < index < len(frames), f"{mode}: out-of-order scene observation")
        previous_index = index
        close(item.get("atRafMs"), frames[index]["rafMs"], f"{mode} observation rAF")
        close(item.get("poseTimeMs"), frames[index]["poseTimeMs"], f"{mode} observation route time")
        data = item.get("data") or {}
        if "weather" in data or "nightFraction" in data:
            observed_weather.append({
                "timeMs": item["poseTimeMs"], "weather": data.get("weather"),
                "nightFraction": data.get("nightFraction"), "precipitation": data.get("precipitation")
            })
        if "local" in data:
            local = data["local"]
            expected = render_coordinate(item["poseTimeMs"])
            require(len(local) == 3 and all(numeric(i) for i in local) and math.dist(local, expected) <= .05,
                    f"{mode}: actual camera does not follow the fixed world-space flight")
            observed_coords += 1
        if "submittedProbes" in data:
            count = data["submittedProbes"]
            require(isinstance(count, int) and 0 <= count <= 10000, f"{mode}: invalid submitted probe count")
            submitted_counts.append(count)
        if "visibleProbes" in data:
            count = data["visibleProbes"]
            require(isinstance(count, int) and 0 <= count <= 10000, f"{mode}: invalid visible probe count")
            visible_counts.append(count)
    wet_night = (
        len(observed_weather) >= 10 and observed_weather[0]["timeMs"] == 0
        and observed_weather[-1]["timeMs"] == DURATION
        and all(
            obs["weather"] == "rain" and numeric(obs["nightFraction"]) and obs["nightFraction"] >= .75
            and numeric(obs["precipitation"]) and obs["precipitation"] > 0 for obs in observed_weather
        )
    )
    return {
        "frameMetrics": derived, "minimum30Observed": derived["minimumFullSecondFps"] >= 30,
        "gpuAfterRouteDrainMs": raw["gpuDrainMs"], "routeWetNightObserved": wet_night,
        "routeActualCameraSamples": observed_coords,
        "actualSubmittedProbeCountRange": [min(submitted_counts), max(submitted_counts)] if submitted_counts else None,
        "actualVisibleProbeCountRange": [min(visible_counts), max(visible_counts)] if visible_counts else None,
        "actualAdaptiveEffect": any(item["actualNewEffects"] for item in effects),
        "adaptation": effects, "cap": cap, "manualTierInspection": verify_manual_tiers(raw, cap),
    }


def verify_cold(raw, events=()):
    require(raw.get("schema") == COLD and numeric(raw.get("timeOrigin")), "cold-start schema or time origin")
    marks = raw["marks"]
    require(all(numeric(m.get("atMs")) and m["atMs"] >= 0 for m in marks), "invalid cold mark clock")
    require(all(b["atMs"] >= a["atMs"] for a, b in zip(marks, marks[1:])), "cold mark time moved backwards")
    index = {row["name"]: row["atMs"] for row in marks}
    require("first-app-submit" in index and "first-app-drained" in index and "interactive" in index,
            "cold startup missing actual submit/drain/readiness phase")
    require(index["first-app-submit"] <= index["first-app-drained"] <= index["interactive"],
            "interactive declared before genuine draw completion")
    nav = raw.get("navigation") or {}
    require(nav.get("type") == "navigate" and nav.get("startTime") == 0,
            "this document is not a standalone navigation")
    loading = raw.get("loadingRaf") or {}
    require(loading.get("observing") is False and loading.get("stamps"), "unobserved cold loading RAF")
    require_summary(loading["stats"], recompute_summary(loading["stamps"]))
    warmup = [m for m in marks if m["name"] == "warmup-stage-complete"]
    require(warmup and "warmup-start" in index and "warmup-complete" in index, "real warmup stage records missing")
    require(index["warmup-start"] <= index["warmup-complete"] <= index["interactive"], "warmup timing suppressed")
    require(all(numeric(w.get("drawSubmitMs")) and numeric(w.get("gpuDrainMs")) for w in warmup), "cold warmup only simulated")
    actions = []
    module_origin = index.get("module-entry")
    for transfer in raw["transfers"]:
        if transfer.get("kind") not in {"enter", "return"}:
            continue
        start = transfer.get("inputEventAtMs")
        start = transfer["receivedAtMs"] if start is None else start
        if (transfer.get("trusted") is not True or transfer.get("status") != "completed"):
            continue
        require(index["interactive"] <= start <= transfer["receivedAtMs"], "accepted transfer before interactive")
        require(transfer["receivedAtMs"] <= transfer["firstSubmitAtMs"] <= transfer["firstDestinationSubmitAtMs"] <= transfer["completedAtMs"],
                "transfer first/destination/final submission missing or invalid")
        stamps, submits = transfer["rafStamps"], transfer["submitEndTimes"]
        require(len(stamps) == len(submits) and bool(stamps), "transfer lacks true rAF submits")
        require_summary(transfer["rawRaf"], recompute_summary(stamps))
        close(transfer["inputToFirstSubmitMs"], submits[0] - start, "cold first actual submit")
        close(transfer["inputToDestinationSubmitMs"], transfer["firstDestinationSubmitAtMs"] - start, "cold destination")
        close(transfer["inputToEndMs"], transfer["completedAtMs"] - start, "cold transfer end")
        # Earlier A2 source used label.includes("return") for kind classification.
        # The actual back handler uses the precise "galaxy-to-recorded-chart"
        # label, not the word "return". Accept this documented case only when
        # correlated with the trusted transition ID, genuine universe restore
        # event in the same recorded module clock, and final rendered layer.
        effective_kind = transfer["kind"]
        reason = "recorded-kind"
        if (effective_kind == "enter" and transfer.get("label") == "galaxy-to-recorded-chart"
            and numeric(module_origin)
            and transfer.get("fields") == {"display": "universe", "layer": "universe"}
            and actions and actions[-1]["kind"] == "enter"
            and actions[-1]["name"] == "chart-to-3d-galaxy"):
            starts = [
                evt for evt in events if evt.get("type") == "transition-start"
                and evt.get("label") == "galaxy-to-recorded-chart" and evt.get("id") == transfer["id"]
                and numeric(evt.get("ms"))
                and abs(module_origin + evt["ms"] - transfer["receivedAtMs"]) <= 5
            ]
            restores = [
                evt for evt in events if evt.get("type") == "restore"
                and evt.get("layer") == "universe" and evt.get("entityId") is None
                and evt.get("projection") == "map" and numeric(evt.get("ms"))
                and transfer["receivedAtMs"] <= module_origin + evt["ms"] <= transfer["completedAtMs"]
            ]
            if len(starts) == 1 and len(restores) == 1:
                effective_kind = "return"
                reason = "exact-recorded-chart-back-label-and-correlated-universe-restore-event"
        actions.append({
            "id": transfer["id"], "kind": effective_kind, "sourceKind": transfer["kind"],
            "classificationBasis": reason, "name": transfer.get("label"),
            "startMs": start, "inputToFirstSubmitMs": transfer["inputToFirstSubmitMs"],
            "inputToDestinationSubmitMs": transfer["inputToDestinationSubmitMs"],
            "inputToEndMs": transfer["inputToEndMs"], "frameMetrics": transfer["rawRaf"],
        })
    require(len(actions) >= 2 and actions[0]["kind"] == "enter" and any(item["kind"] == "return" for item in actions[1:]),
            "trusted initial entry and return in the same cold document not evidenced")
    return {
        "navigationToFirstSubmitMs": index["first-app-submit"],
        "navigationToFirstDrainMs": index["first-app-drained"],
        "navigationToInteractiveMs": index["interactive"],
        "warmupMs": index["warmup-complete"]-index["warmup-start"],
        "warmup": warmup, "loadingFrameMetrics": loading["stats"], "trustedTransfers": actions
    }


def check_route_thermals(record):
    """Correlate host telemetry wall clock with native document clock."""
    origin = record["cold"].get("timeOrigin")
    samples = record.get("hardware") or []
    if not samples or not numeric(origin):
        return {"complete": False}
    rows = sorted(
        ((datetime.fromisoformat(s["at"]).timestamp()*1000-origin, s["tempC"]) for s in samples),
        key=lambda p:p[0]
    )
    if not all(numeric(t) and numeric(c) for t, c in rows):
        return {"complete": False}
    result = {"samples": len(rows), "maxC": max(c for _, c in rows)}
    for mode in ("locked","adaptive"):
        raw = record[mode]
        start, end = raw["frames"][0]["rafMs"], raw["frames"][-1]["rafMs"]
        previous = [(t,c) for t,c in rows if t <= start]
        during = [(t,c) for t,c in rows if start < t <= end]
        if not previous or not during:
            result[mode] = {"complete": False}
            continue
        t,c = previous[-1]
        gap = start-t
        result[mode] = {
            "complete": gap <= 2000 and c < 70 and max(c for _,c in during) < 82,
            "temperatureCBefore": c, "telemetryAgeMs": gap, "peakCWithinRoute": max(c for _,c in during)
        }
    result["complete"] = result["maxC"] < 82 and all(result[m]["complete"] for m in ("locked","adaptive"))
    return result


def audit(record):
    lock = verify_route(record["locked"], "locked")
    adaptive = verify_route(record["adaptive"], "adaptive")
    require(record["locked"]["fixture"] == record["adaptive"]["fixture"], "locked/adaptive not the same stable scene fixture")
    require(backend_signature(record["locked"]["backend"]) == backend_signature(record["adaptive"]["backend"]),
            "locked/adaptive not the same hardware device profile")
    condition = record["locked"]["fixture"]
    cold_result = verify_cold(record["cold"], record.get("events", []))
    labels = record.get("protocol") or {}
    externally_logged = all(labels.get(key) is True for key in (
        "sameDeviceSession", "noCaptureDuringTiming", "oneHeavyJob", "freshColdProfile", "offlineLoopbackOnly"
    ))
    temperatures = labels.get("temperatureC") or {}
    thermostat = (
        numeric(temperatures.get("before")) and temperatures["before"] < 70
        and numeric(temperatures.get("max")) and temperatures["before"] <= temperatures["max"] < 82
    )
    network = record.get('network') or {}
    no_network_errors = all(network.get(key) == [] for key in ('external', 'writes', 'errors', 'bad'))
    thermal_routes = check_route_thermals(record)
    trusted_test = externally_logged and thermostat and thermal_routes.get('complete') is True and no_network_errors and record.get('ok') is True
    fixture_observed = (
        all(m["routeWetNightObserved"] and m["routeActualCameraSamples"] >= 10
            and m["actualSubmittedProbeCountRange"] == [10000, 10000] for m in (lock, adaptive))
        and condition.get("logicalProbes") == 10000 and bool(condition.get("core"))
    )
    tier_coverage = adaptive["cap"] == 0 or adaptive["actualAdaptiveEffect"] or adaptive["manualTierInspection"]["complete"]
    return {
        "recomputed": True,
        "qualityTierCoverage": tier_coverage,
        "routeThermalTelemetry": thermal_routes,
        "methodMetadataComplete": trusted_test,
        "fixtureObservationsComplete": fixture_observed,
        "runEvidenceInternallyComplete": trusted_test and fixture_observed and tier_coverage,
        "g0CreatorAcceptance": False,
        "cold": cold_result, "locked": lock, "adaptive": adaptive,
        "notAProofOf": ["physical display scan-out", "four-size usability", "weak hardware coverage", "G0 creator acceptance"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=pathlib.Path)
    args = parser.parse_args()
    try:
        raw = json.loads(args.recording.read_text(encoding="utf-8-sig"))
        print(json.dumps(audit(raw), ensure_ascii=True, allow_nan=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError) as exc:
        print(json.dumps({"recomputed":False, "error":str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


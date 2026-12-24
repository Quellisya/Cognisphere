"""Synthetic CPU fixtures for audit.py; no browser, no real RTX benchmark evidence."""
import copy
import unittest

import audit


def mocked_browser(kind, step=20):
    frames = []
    after_tier_at = 1000 // step + (1000 % step > 0) if kind == "adaptive" and step > 36 else None
    for offset in range(0, audit.DURATION + step, step):
        i = len(frames)
        frames.append(dict(
            rafMs=100 + offset, elapsedMs=offset, poseTimeMs=min(offset, audit.DURATION),
            drawStartMs=101 + offset, drawEndMs=104 + offset,
            level=1 if after_tier_at is not None and i >= after_tier_at else 0,
        ))
    base = {
        "kind": "webgpu", "version": "187", "context": "GPUCanvasContext",
        "device": "GPUDevice", "queue": "GPUQueue", "lost": False, "errors": [],
        "actualSize": [2560,1600], "adapter": {"vendor": "SYNTHETIC only test"},
        "first": {"commandBuffers": 1, "swapTexture": {"width": 2560, "height": 1600, "format": "test"}},
    }
    tier0 = dict(level=0, maxLevel=1, activeEffects=[])
    tier1 = dict(
        level=1, maxLevel=1, activeEffects=["rain-draw-count"], rainVisible=True,
        rainSamples=165, rainSamplesFull=300,
    )
    fixture = {"logicalProbes": 10000, "core": {"terrain": "TEST"}}
    transitions = []
    if after_tier_at is not None:
        f = frames[after_tier_at]
        transitions.append(dict(
            frameIndex=after_tier_at, **{"from": 0}, to=1, elapsedMs=f["elapsedMs"], atRafMs=f["rafMs"],
            trigger=dict(p95Ms=step, fractionOver33_4=1.0, sampleCount=min(32, after_tier_at)),
            before=tier0, after=tier1
        ))
    observations = []
    for i, f in enumerate(frames):
        if (f["elapsedMs"] % 1000) == 0 or i == len(frames)-1:
            local = audit.render_coordinate(f["poseTimeMs"])
            observations.append({
                "frameIndex": i, "atRafMs": f["rafMs"], "poseTimeMs": f["poseTimeMs"],
                "data": {"weather": "rain", "nightFraction": 1, "precipitation": .8, "submittedProbes":10000, "local": local},
            })
    return dict(
        schema=audit.SCHEMA, mode=kind, error=None,
        route={"id":audit.ROUTE,"waypoints":copy.deepcopy(audit.WAYS),"durationMs":audit.DURATION},
        qualityPolicy=audit.POLICY, qualityAtStart=tier0, qualityAtEnd=tier1 if transitions else tier0,
        qualityTransitions=transitions, fixture=fixture, fixtureAfter=copy.deepcopy(fixture),
        backend={**base,"frames":123}, backendAfter={**copy.deepcopy(base),"frames":123+len(frames)},
        frames=frames, observations=observations,
        stats=audit.recompute_summary([x["rafMs"] for x in frames]), gpuDrainMs=9,
    )


def cold_trace():
    marks = [
        {"name":"instrumentation-entry","atMs":100},
        {"name":"first-app-submit","atMs":200},
        {"name":"first-app-drained","atMs":230},
        {"name":"warmup-start","atMs":240},
        {"name":"warmup-stage-complete","atMs":560,"id":"a2.test","drawSubmitMs":30,"gpuDrainMs":10},
        {"name":"warmup-complete","atMs":580},
        {"name":"interactive","atMs":601},
    ]
    def transfer(kind, start):
        stamps = [start+16,start+32,start+48,start+64]
        submits = [x+3 for x in stamps]
        return dict(
            id=kind, label=kind, kind=kind, trusted=True, status="completed", inputEventAtMs=start,
            receivedAtMs=start+3, firstSubmitAtMs=submits[0], firstDestinationSubmitAtMs=submits[-1],
            completedAtMs=submits[-1]+1, rafStamps=stamps, submitEndTimes=submits,
            inputToFirstSubmitMs=submits[0]-start, inputToDestinationSubmitMs=submits[-1]-start,
            inputToEndMs=submits[-1]+1-start, rawRaf=audit.recompute_summary(stamps),
        )
    intervals = [110,126,426,442,458,474,490,506,560,576,592]
    return dict(
        schema=audit.COLD, timeOrigin=12000, navigation={"type":"navigate","startTime":0},
        marks=marks, loadingRaf=dict(observing=False, stamps=intervals, stats=audit.recompute_summary(intervals)),
        transfers=[transfer("enter", 810),transfer("return", 1000)],
    )


class AuditTests(unittest.TestCase):
    def test_percentile_uses_raw_and_counts_zero_full_seconds(self):
        data = audit.recompute_summary([0,20,40,60,1700,3400,3410])
        self.assertEqual(data["p95Ms"], 1700)
        self.assertEqual(data["p99Ms"], 1700)
        self.assertEqual(data["perFullSecond"], [3,1,0])
        self.assertEqual(data["minimumFullSecondFps"], 0)

    def test_report_distinguishes_valid_computation_from_missing_browser_provenance(self):
        raw = dict(locked=mocked_browser("locked"), adaptive=mocked_browser("adaptive", 50), cold=cold_trace())
        report = audit.audit(raw)
        self.assertTrue(report["recomputed"])
        self.assertTrue(report["fixtureObservationsComplete"])
        self.assertFalse(report["methodMetadataComplete"])
        self.assertFalse(report["runEvidenceInternallyComplete"])
        self.assertTrue(report["locked"]["minimum30Observed"])
        self.assertFalse(report["adaptive"]["minimum30Observed"])
        self.assertTrue(report["adaptive"]["actualAdaptiveEffect"])
        self.assertEqual(report["cold"]["navigationToInteractiveMs"], 601)
        self.assertFalse(report["g0CreatorAcceptance"])

    def test_wrong_native_resolution_and_fabricated_quality_fail(self):
        wrong = mocked_browser("locked")
        wrong["backend"]["actualSize"] = [1920,1080]
        with self.assertRaisesRegex(ValueError, "buffer"):
            audit.verify_route(wrong,"locked")
        wrong = mocked_browser("adaptive",50)
        wrong["qualityTransitions"][0]["frameIndex"] += 1
        with self.assertRaisesRegex(ValueError, "different timestamps"):
            audit.verify_route(wrong,"adaptive")

    def test_no_same_fixture_or_measured_geometry_swap_cannot_pair(self):
        raw = dict(locked=mocked_browser("locked"), adaptive=mocked_browser("adaptive", 50), cold=cold_trace())
        raw["adaptive"]["fixture"]["core"]["terrain"] = "OTHER"
        raw["adaptive"]["fixtureAfter"]["core"]["terrain"] = "OTHER"
        with self.assertRaisesRegex(ValueError, "not the same stable scene"):
            audit.audit(raw)

    def test_hidden_warm_coverage_or_untrusted_interaction_not_cold_acceptance(self):
        cold = cold_trace()
        cold["transfers"][0]["trusted"] = False
        with self.assertRaisesRegex(ValueError, "trusted initial entry"):
            audit.verify_cold(cold)

    def test_specific_label_only_corrects_back_with_same_session_restore(self):
        cold = cold_trace()
        cold["marks"].insert(1, {"name":"module-entry","atMs":100})
        first, back = cold["transfers"]
        first["label"] = "chart-to-3d-galaxy"
        back.update(id=2, kind="enter", label="galaxy-to-recorded-chart", fields={"display":"universe","layer":"universe"})
        events = [
            {"type":"transition-start","id":2,"label":"galaxy-to-recorded-chart","ms":903},
            {"type":"restore","layer":"universe","entityId":None,"projection":"map","ms":950},
        ]
        verified = audit.verify_cold(cold, events)
        self.assertEqual(verified["trustedTransfers"][1]["kind"], "return")
        self.assertEqual(verified["trustedTransfers"][1]["sourceKind"], "enter")
        self.assertEqual(cold["transfers"][1]["kind"],"enter")
        with self.assertRaisesRegex(ValueError, "trusted initial entry"):
            audit.verify_cold(cold, events[:1])
        events[-1]["ms"] = 2000
        with self.assertRaisesRegex(ValueError, "trusted initial entry"):
            audit.verify_cold(cold, events)

    def test_actual_camera_and_probe_claims_checked_separately(self):
        run = mocked_browser("locked")
        run["observations"][0]["data"]["local"][0] += 10
        with self.assertRaisesRegex(ValueError, "actual camera"):
            audit.verify_route(run,"locked")
        run = mocked_browser("locked")
        run["observations"][0]["data"]["weather"] = "clear"
        m = audit.verify_route(run,"locked")
        self.assertFalse(m["routeWetNightObserved"])
        self.assertEqual(m["actualSubmittedProbeCountRange"], [10000,10000])
        self.assertIsNone(m["actualVisibleProbeCountRange"])


if __name__ == "__main__":
    unittest.main()


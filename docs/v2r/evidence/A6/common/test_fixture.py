"""A6 common static and loopback smoke: no browser, Blender, GPU, or external requests."""
from __future__ import annotations

import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import sys
import unittest
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent
for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
sys.path.insert(0, str(ROOT.parents[1]/"A5/pipeline"))

from build_fixture import glb_json, make, sha
from first_surface import hit


def open_module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    v = importlib.util.module_from_spec(s)
    s.loader.exec_module(v)
    return v


class CommonFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads((ROOT/"fixture.json").read_bytes())
        f = cls.fixture
        cls.shipped = [f["scene"], *f["assets"], f["probe"], *f["environment"]["faces"]]

    def test_reproducible_files(self):
        f, files = make()
        self.assertEqual(json.loads(json.dumps(f)), self.fixture)
        self.assertEqual(len(files), 8)
        for path,b in files.items():
            self.assertEqual(b, path.read_bytes(), path.name)

    def test_embedded_geometry_and_order(self):
        f = self.fixture
        self.assertEqual(f["resolution"], dict(width=2560,height=1600,dpr=1,renderScale=1))
        self.assertEqual(f["scene"]["buildingCount"], 293)
        for d in [f["scene"],*f["assets"]]:
            path = ROOT.parents[4]/d["url"][1:]
            b = path.read_bytes()
            self.assertEqual(d["bytes"],len(b))
            self.assertEqual(d["sha256"],sha(b))
            j = glb_json(b)
            self.assertEqual(d["sourceTriangles"],sum(
                j["accessors"][p["indices"]]["count"]//3
                for m in j["meshes"] for p in m["primitives"]))
            if d is f["scene"]:
                nodes = {n["name"]:n["extras"] for n in j["nodes"]}
                self.assertEqual(len(nodes),17)
                self.assertEqual(sum(n.startswith("A6_FAR_DECOR_") for n in nodes), 4)
                self.assertEqual([n for n,e in nodes.items() if e.get("protected")], d["protectedNodes"])
                self.assertEqual(sum(n["triangleCount"] for n in nodes.values()),110990)

    def test_all_quality_levels_only_change_auxiliary_effects(self):
        f = self.fixture
        q = f["quality"]["levels"]
        self.assertTrue(f["quality"]["fixedGeometry"])
        self.assertTrue(f["quality"]["fixedInternalResolution"])
        self.assertEqual([x["level"] for x in q],[0,1,2,3])
        self.assertEqual([x["reflectionSize"] for x in q],[128]*4)
        self.assertEqual([x["farSetCount"] for x in q],[4]*4)
        self.assertEqual([x["rainCount"] for x in q],[2048,1024,1024,1024])
        self.assertEqual([x["shadowMapSize"] for x in q],[2048,2048,1024,1024])
        self.assertEqual([x["pointLightCount"] for x in q],[12,12,12,5])
        self.assertEqual([x["tier"] for x in f["lights"]["points"]],
                         ["subject"]*5 + ["peripheral"]*7)

    def test_probe_prefix_records(self):
        f = self.fixture
        b = (ROOT/"probe-f32le.bin").read_bytes()
        p = f["probe"]
        self.assertEqual(p["sha256"],sha(b))
        self.assertEqual(p["counts"],[100,1000,10000])
        self.assertEqual((p["strideFloats"],p["triangleCountPerProbe"]),(4,8))
        r = list(struct.iter_unpack("<4f", b))
        self.assertEqual(len(r),p["count"])
        self.assertEqual(len(r), len(set(v[:3] for v in r)))
        self.assertTrue(all(all(math.isfinite(x) for x in row) for row in r))
        self.assertTrue(all(-400 <= x <= 400 and -300 <= z <= 140 and 0 < y
                            and .119 < rad < .291 for x,y,z,rad in r))
        for n in p["counts"]:
            self.assertTrue(all(any((x>=0)==a and (z>=0)==b for x,y,z,d in r[:n])
                                for a in [False,True] for b in [False,True]))

    def test_world_inspection_rays(self):
        f = self.fixture
        cases = [("e1-1m","landmark.ai.core.ring-bay","LM.RT.E1.Front.Index",1.0),
                 ("foldleaf-front","generic.foldleaf.library.entry","P01_LeftLeaf",4.281578),
                 ("foldleaf-oblique","generic.foldleaf.library.entry","W01_FixedCassette",4.603070)]
        self.assertEqual(max(r["t"] for r in f["route"]),16.5)
        # Decode the physical triangles of *all* scene assets to detect foreground occlusion,
        # not a ray from only the expected asset. Pure CPU, double-sided, not an optical pick test.
        for cam,expected,mesh,distance in cases:
            pose = next(x for x in f["route"] if x["id"] == cam)
            intersections = []
            for d in [f["scene"],*f["assets"]]:
                pos = d.get("position",[0]*3)
                self.assertEqual(d.get("rotation",[0,0,0,1]),[0,0,0,1])
                self.assertEqual(d.get("scale",[1,1,1]),[1,1,1])
                eye = [x-y for x,y in zip(pose["eye"],pos)]
                target = [x-y for x,y in zip(pose["target"],pos)]
                try:
                    result = hit(ROOT.parents[4]/d["url"][1:], eye, target)
                except ValueError as e:
                    if str(e) != "no physical GLB triangle was hit":
                        raise
                else:
                    if pose["near"] <= result["distanceM"] <= pose["far"]:
                        intersections.append((d["id"],result))
            closest, answer = min(intersections,key=lambda v:v[1]["distanceM"])
            self.assertEqual(closest,expected,(cam,answer))
            self.assertEqual(answer["node"].split(".")[0] if cam!="e1-1m" else answer["node"],mesh)
            self.assertAlmostEqual(answer["distanceM"],distance,places=4)
            print(f"\n{cam} common closest triangle: {answer['node']}, {answer['distanceM']:.6f} m")

    def test_only_loopback_fetches_exact_assets(self):
        serve = open_module("a6_server",ROOT.parent/"benchmark/serve.py")
        opener = build_opener(ProxyHandler({}))
        with serve.serving() as host:
            with opener.open(host+"/",timeout=5) as entry:
                self.assertEqual(entry.status,200)
                self.assertIn(b"benchmark.js",entry.read())
                self.assertIn("connect-src 'self' blob:",entry.headers["Content-Security-Policy"])
            home = "/docs/v2r/evidence/A6/common/fixture.json"
            with opener.open(host+home,timeout=5) as r:
                self.assertEqual(r.read(),(ROOT/"fixture.json").read_bytes())
            for d in self.shipped:
                with opener.open(host+d["url"],timeout=5) as r:
                    self.assertEqual(r.status,200)
                    self.assertEqual(int(r.headers["Content-Length"]),d["bytes"])
                    self.assertEqual(sha(r.read()),d["sha256"],d["url"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

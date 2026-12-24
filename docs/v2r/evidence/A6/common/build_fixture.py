"""Emit and verify the A6 comparison fixture. Runtime assets require no Python.

Run from the repository root: python -B docs/v2r/evidence/A6/common/build_fixture.py
Add --verify for byte-for-byte validation without writing anything.
The coastal mesh itself is rebuilt separately, with a6_coast.py.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import zlib

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[1]
REPO = HERE.parents[4]
A4_LAYOUT = EVIDENCE / "A4/city/city_layout.py"
A5 = EVIDENCE / "A5"
COUNTS = [100, 1000, 10000]
CUBE_N = 128
CUBE_AXES = ("px", "nx", "py", "ny", "pz", "nz")
SEED = 620118
COMMON = "cognisphere.a6.fixture/1"
A5_COMMIT = "6929414261bf1a97e1eb3319489970c2215ee7f9"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def descriptor(path: Path, data: bytes | None = None, **details) -> dict:
    data = path.read_bytes() if data is None else data
    return dict(url="/" + path.relative_to(REPO).as_posix(), sha256=sha(data),
                bytes=len(data), **details)


def checked_bytes(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    require(sha(data) == expected, f"A5 committed source drift: {path.name}")
    return data


def glb_json(data: bytes) -> dict:
    require(len(data) > 28, "truncated GLB")
    tag, version, length, n, json_tag = struct.unpack_from("<4sIII4s", data)
    require((tag, version, length, json_tag) == (b"glTF", 2, len(data), b"JSON")
            and n % 4 == 0 and 28 + n <= len(data), "invalid GLB header")
    bin_n, bin_tag = struct.unpack_from("<I4s", data, 20 + n)
    require(bin_tag == b"BIN\0" and 28 + n + bin_n == len(data), "invalid GLB buffer")
    j = json.loads(data[20:20+n])
    require(sum("uri" not in x for x in j.get("buffers", [])) == 1
            and len(j["buffers"]) == 1, "external GLB geometry")
    require(all("uri" not in im and "bufferView" in im for im in j.get("images", [])),
            "external GLB image")
    return j


def png_chunk(k, b):
    return struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))


def byte_srgb(v: float) -> int:
    v = min(1, max(0, v))
    return round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1/2.4) - .055))


def cube_face(axis: str) -> bytes:
    """OpenGL cube-coordinate face order, image row zero is top. Sign-symmetric in X/Z."""
    def rgb(u, v):
        x, y, z = {
            "px": (1, -v, -u), "nx": (-1, -v, u),
            "py": (u, 1, v), "ny": (u, -1, -v),
            "pz": (u, -v, 1), "nz": (-u, -v, -1),
        }[axis]
        mag = math.sqrt(x*x + y*y + z*z)
        x, y, z = x/mag, y/mag, z/mag
        sky = max(y, 0)
        above = math.exp(-((y-.19)/.18)**2)
        # Wide cloudy artificial sky plus a narrow amber waterfront bounce. No photo, no UI overlays.
        lobes = (x**4 + z**4) / max(1.e-7, (x*x + z*z)**2)
        amber = math.exp(-((y+.035)/.083)**2) * (.25 + .75 * lobes ** 4)
        base = (.018 + .030*sky, .027 + .049*sky, .042 + .10*sky)
        haze = (.10*above, .17*above, .27*above)
        below = .48 + .52*min(1, max(0, 1+7*y))
        return [byte_srgb((base[i]+haze[i])*below+amber*w)
                for i, w in enumerate((.24,.117,.029))]
    scan = bytearray()
    for iy in range(CUBE_N):
        scan.append(0)
        for ix in range(CUBE_N):
            scan.extend(rgb((2*ix+1)/CUBE_N-1, (2*iy+1)/CUBE_N-1))
    h = struct.pack(">IIBBBBB", CUBE_N, CUBE_N, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", h) + png_chunk(b"sRGB", b"\x00")
            + png_chunk(b"IDAT", zlib.compress(scan, 9)) + png_chunk(b"IEND", b""))


def probes() -> bytes:
    """Shuffled grid (20 x 10 x 5 x 10), deterministic prefixes across the same plot.
    XYZ in metres; fourth component is the radius. One unit octahedron per logical node.
    This is not a 10k-building benchmark; hidden and off-camera probes may count as submitted.
    """
    spec = importlib.util.spec_from_file_location("a4_city", A4_LAYOUT)
    require(spec is not None and spec.loader is not None, "missing A4 terrain source")
    terra = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(terra)
    state = SEED ^ 0xA61
    def rand():
        nonlocal state
        state = (state * 1664525 + 1013904223) & 0xffffffff
        return (state + .5) / 4294967296
    cells = [(x,z,h,k) for x in range(20) for z in range(10)
             for h in range(5) for k in range(10)]
    for j in range(len(cells)-1, 0, -1):
        k = int(rand() * (j+1))
        cells[j], cells[k] = cells[k], cells[j]
    buf = bytearray()
    for ix, iz, level, j in cells:
        x = -400 + (ix + (j+rand())/10)*40
        z = -300 + (iz + rand())*44
        y = max(0, terra.height(x,-z)) + 2 + level * 7 + rand()*5
        radius = .12 + rand()*.17
        buf += struct.pack("<4f", x,y,z,radius)
    return bytes(buf)


def vecadd(v, point):
    return [round(a+b, 10) for a,b in zip(v,point,strict=True)]


def pose(name, label, t, eye, target, fov=50, up=(0,1,0), near=.1, far=2200, **extra):
    return dict(id=name, label=label, t=t, eye=eye, target=target, up=up,
                fovY=fov, near=near, far=far, **extra)


def make() -> tuple[dict, dict[Path, bytes]]:
    lock = json.loads((A5 / "viewer/asset-lock.json").read_bytes())
    landmark_id, entry_id, plaque_id = ("landmark.ai.core.ring-bay",
                                       "generic.foldleaf.library.entry", "matrix-research.identity")
    lm_cam = A5 / "landmark/cameras.json"
    en_cam = A5 / "generic/runtime/entry-contract.json"
    pl_preset = A5 / "generic/runtime/matrix-research-entry.json"
    lm_data = json.loads(checked_bytes(lm_cam, lock[landmark_id]["cameraSHA256"]))
    en_views = json.loads(checked_bytes(en_cam, lock[entry_id]["cameraSHA256"]))["views"]
    pl_data = json.loads(checked_bytes(pl_preset, lock[plaque_id]["presetSHA256"]))
    attach = pl_data["attachments"][0]
    require(attach["id"] == plaque_id and attach["sha256"] == lock[plaque_id]["glbSHA256"],
            "A5 matrix relative installation data mismatch")
    mount = [100,.91,57.18]
    paths = [
        (landmark_id, A5 / "landmark/landmark-junction.glb", [0,0,0]),
        (entry_id, A5 / "generic/runtime/foldleaf-entry.glb", mount),
        (plaque_id, A5 / "generic/runtime/matrix-marker.glb",
         vecadd(mount, attach["world_origin_gltf_m"])),
    ]
    assets = []
    for subject, path, p in paths:
        data = checked_bytes(path, lock[subject]["glbSHA256"])
        j = glb_json(data)
        assets.append(descriptor(path, data, id=subject, position=p,
                                 rotation=[0,0,0,1], scale=[1,1,1],
                                 sourceTriangles=sum(j["accessors"][p["indices"]]["count"]//3
                                    for m in j["meshes"] for p in m["primitives"])))
    scene = HERE / "arclight-tidebay.glb"
    layout = json.loads((HERE / "city-layout.json").read_bytes())
    data = scene.read_bytes()
    j = glb_json(data)
    nodes = {n["name"]:n["extras"] for n in j["nodes"]}
    require(nodes == layout["glbNodes"], "GLB node metadata / city layout mismatch")
    require(all(x["a6Shadow"] in ("both","receive","none","cast") for x in nodes.values()),
            "coast shadow semantics incomplete")
    require([n for n in nodes if n.startswith("A6_FAR_DECOR_")] ==
            [f"A6_FAR_DECOR_{i}" for i in range(4)], "all four actual far node groups must exist")
    require({"A6_COAST_TERRAIN","A6_WATER_SURFACE","A6_FOLDLEAF_SHELL"} <= nodes.keys(),
            "missing protected coast asset")
    require(layout["buildingCount"] == len(layout["occupiedLots"]) and layout["buildingCount"] >= 250,
            "city stress fixture too sparse")
    files = {}
    faces = []
    for axis in CUBE_AXES:
        path = HERE / "reflection" / f"{axis}.png"
        b = files[path] = cube_face(axis)
        faces.append(descriptor(path, b, axis=axis))
    path = HERE / "probe-f32le.bin"
    b = files[path] = probes()
    require(len(b) == 16*COUNTS[-1], "probe dataset count not 10k")
    px = descriptor(path, b, count=COUNTS[-1], counts=COUNTS, strideFloats=4, littleEndian=True,
                    format="float32-le x, y, z, radius", triangleCountPerProbe=8,
                    material=dict(colorLinear=[.16,.36,.40], emissiveLinear=[.018,.043,.051],
                                  metalness=.22, roughness=.48))
    lm = next(x for x in lm_data["presets"] if x["id"] == "v08-front")
    route = [
        pose("coast", "01 滨海山谷 · 雨夜总览", 0, [-213,114,360], [10,30,-10], 44),
        pose("quay", "02 海堤与积水街面 · 航向街区", 3.6, [-52,46,178], [12,27,-32], 51),
        pose("dense", "03 密集滨海街区 · 核心受力场景", 7.6, [126,54,120], [93,11,20], 62),
        pose("e1-1m", "04 地标轴盖 · A5 原始 1 米", 10.9, lm["camera"], lm["target"],
             lm["fovYDegrees"], lm["up"], lm["near"], lm["far"], transition="cut", hold=True,
             inspection=dict(assetId=landmark_id, sourcePose=lm["id"],
                             sourceSurfaceDistanceM=lm["surfaceDistanceM"],
                             expectedRuntimeNode=lm["expectedRuntimeNode"])),
    ]
    for key,t,label in [("front", 12.8, "05 折页馆入口 · 雨夜正面"),
                        ("oblique", 16.5, "06 折页馆入口 · 同一门窗斜侧")]:
        q = en_views[key]
        g = q["gltf"]
        route.append(pose(f"foldleaf-{key}", label, t, vecadd(mount, g["eye"]),
                          vecadd(mount, g["target"]), q["vfov_deg"], g["up"], *q["clip_m"],
                          transition=("cut" if key=="front" else "smooth"),
                          inspection=dict(assetId=entry_id, sourcePose=q["camera"],
                                          sourceSurfaceDistanceM=q["centre_hit"]["distance_m"])))
    # Ordered lists preserve 5 subject-protection lights before 7 optional peripheral ones.
    to_point = [
        ("entrance-warm", [98.55,5.35,59.05], [1,.54,.26], 14, 72),
        ("entrance-window", [107.15,4.95,58.52], [.42,.69,1], 16, 72),
        ("landmark-e1", [33.1,18.5,8.8], [.73,.87,1], 15, 72),
        ("landmark-lower-ring", [1,25,16], [1,.53,.27], 39, 529),
        ("quay-approach", [-12,4.25,165.0], [1,.56,.31], 31, 360),
        ("quay-west", [-103,4.8,198], [1,.50,.24], 35, 450),
        ("quay-east", [143,4.8,198], [1,.56,.32], 34, 460),
        ("branch-east", [158,6.8,116], [.36,.69,1], 35, 408),
        ("future-terminal", [224,5.65,-70], [.43,.75,1], 30, 340),
        ("quay-south", [52,4.6,175], [.66,.82,1], 30, 315),
        ("plaza-east", [78,9.6,61], [1,.59,.32], 39, 470),
        ("plaza-west", [-75,10.4,45], [1,.58,.28], 45, 530),
    ]
    points = [dict(id=n,position=p,colorLinear=c, range=r,intensity=i,
                   tier="subject" if k<5 else "peripheral")
              for k,(n,p,c,r,i) in enumerate(to_point)]
    f = dict(
        schema=COMMON, title="潮弧海湾 · 三引擎雨夜共同试验场", units="metres",
        coordinates="right-handed +Y up, +X east, -Z north; glTF [x,z,-y] from Blender",
        resolution=dict(width=2560,height=1600,dpr=1,renderScale=1),
        scene=descriptor(scene,data,id="a6.arclight.tidebay", buildingCount=layout["buildingCount"],
                         sourceTriangles=sum(e["triangleCount"] for e in nodes.values()),
                         protectedNodes=[n for n, e in nodes.items() if e.get("protected")]),
        assets=assets, probe=px,
        weather=dict(id="rainy-night", seed=SEED, skyLinear=[.026,.042,.074],
                     fog=dict(colorLinear=[.035,.064,.096],near=44,far=830),
                     rain=dict(seed=SEED,maxCount=2048,colorLinear=[.56,.73,.91],opacity=.31),
                     water="A6_WATER_SURFACE geometry and normal map, common environment specular; no SSR"),
        environment=dict(kind="direction-dependent cube reflection",faces=faces,intensity=.74,
                         reflectionSize=128, colorSpace="sRGB", toneMapping="none", exposureEV=0),
        lights=dict(directional=dict(id="moon",toLight=[-5,9,7],colorLinear=[.56,.72,1],intensity=1.22),
                    hemisphere=dict(skyLinear=[.31,.46,.66],groundLinear=[.135,.115,.095],intensity=.62),
                    points=points),
        shadow=dict(directional=dict(center=[43,10,42],extent=152,lightDistance=260,
                                     near=20,far=550,bias=-.00035,normalBias=.04)),
        quality=dict(fixedGeometry=True, fixedInternalResolution=True,
                     levels=[dict(level=k, rainCount=rain, shadowMapSize=sh, pointLightCount=pt,
                                  reflectionSize=128, farSetCount=4, drop=drop)
                         for k,(rain,sh,pt,drop) in enumerate([
                             (2048,2048,12,"none"),
                             (1024,2048,12,"rain only"),
                             (1024,1024,12,"directional shadow resolution after rain"),
                             (1024,1024,5,"peripheral point lights after rain and shadow"),
                         ])]),
        route=route,
        provenance=dict(a5Commit=A5_COMMIT, a4Source=A4_LAYOUT.relative_to(REPO).as_posix(),
                        a4SourceSHA256=sha(A4_LAYOUT.read_bytes()), entryContractSHA256=sha(en_cam.read_bytes()),
                        landmarkCameraSHA256=sha(lm_cam.read_bytes()), matrixPresetSHA256=sha(pl_preset.read_bytes()),
                        layoutSHA256=sha((HERE / "city-layout.json").read_bytes()),
                        rainSourceSHA256=sha((HERE / "shared-fx.mjs").read_bytes())),
    )
    files[HERE / "fixture.json"] = (json.dumps(f, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    return f, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    f, files = make()
    for p,b in files.items():
        if args.verify:
            require(p.read_bytes() == b, f"generated content mismatch: {p.name}")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
    print(json.dumps(dict(result="verified" if args.verify else "generated",
                          output_files=len(files), exactGLBs=len(f["assets"])+1,
                          coastTriangles=f["scene"]["sourceTriangles"],
                          coastBuildings=f["scene"]["buildingCount"],
                          fixtureSHA256=sha(files[HERE/"fixture.json"]),
                          routeSeconds=f["route"][-1]["t"]), ensure_ascii=False))


if __name__ == "__main__":
    main()


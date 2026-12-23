"""Re-export the two original native sources without the project tree; verify exact bytes. Standard library only."""
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument("--blender", required=True)
p.add_argument("--report", type=Path, help="optional JSON path; otherwise print only")
a = p.parse_args()
blender = str(Path(a.blender).resolve()) if Path(a.blender).is_file() else (shutil.which(a.blender) or a.blender)

def digest(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()

def run_native(dir, original, script, glb):
    src = dir/"input"; out = dir/"output"
    src.mkdir(parents=True); out.mkdir()
    assert not list(out.iterdir())
    native = src/original; exp = src/script
    shutil.copyfile(ROOT/"model"/original, native)
    shutil.copyfile(ROOT/"source"/script, exp)
    env = os.environ.copy()
    for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
        env[key] = "1"
    for key, sub in (("BLENDER_USER_CONFIG","config"),("BLENDER_USER_SCRIPTS","scripts"),("BLENDER_USER_DATAFILES","data"),("BLENDER_USER_EXTENSIONS","ext")):
        path = dir/sub; path.mkdir(); env[key] = str(path)
    result = subprocess.run([blender, "--factory-startup","--disable-autoexec","-b","-t","1",str(native),"--python-exit-code","9","-P",str(exp),"--","--out",str(out/glb)], cwd=dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=170, check=False)
    if result.returncode != 0:
        raise RuntimeError("Native clean export failed for " + original + ":\n" + result.stdout[-2800:].decode("utf8","replace"))
    ref = ROOT/"runtime"/glb; make = out/glb
    if ref.read_bytes() != make.read_bytes():
        raise AssertionError("Raw bytes differ: " + glb + ", " + digest(make) + " != " + digest(ref))
    record = {"number_of_input_files":len(list(src.iterdir())), "inputs":[{"filename":native.name,"sha256":digest(native)},{"filename":exp.name,"sha256":digest(exp)}], "candidate":glb, "sha256":digest(make),"bytes":make.stat().st_size,"raw_byte_for_byte_match":True}
    if (out/"export-audit.json").is_file():
        audit=json.loads((out/"export-audit.json").read_text(encoding="utf8"))
        record["blender"]=audit["tool"]
        record["triangle_count"]=audit["candidate_triangles"]
        record["attrs"]={"primitives":audit["primitives_by_material"],"uv0":audit["UV0_primitives"],"tangent":audit["tangent_primitives"]}
    return record

with tempfile.TemporaryDirectory(prefix="a5_frozen_native_") as t:
    temp=Path(t)
    results=[run_native(temp/"entry","foldleaf-entry-hi.blend","export_entry.py","foldleaf-entry.glb"),run_native(temp/"plate","matrix-marker.blend","export_matrix_marker.py","matrix-marker.glb")]

preset=json.loads((ROOT/"runtime"/"matrix-research-entry.json").read_text(encoding="utf8"))
assert preset["instance_id"]=="math.matrix-multiplication.research-center.entry" and preset["attachments"][0]["sha256"]==results[1]["sha256"]
check={"source":"separate empty input/output directories and factory Blender processes; only native file and its single export script for each import", "preset_sha256":digest(ROOT/"runtime"/"matrix-research-entry.json"),"preset_references_verified":True,"samples":results,"pass":True}
serialized=json.dumps(check,indent=2,ensure_ascii=False)+"\n"
if a.report:
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(serialized,encoding="utf8")
print(serialized)

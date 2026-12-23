"""Independent structural checks for the two A4 concept boards (no claims about application behavior)."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
def check(root):
 def byid(tree,id): return next(e for e in tree.iter() if e.get("id")==id)
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 with tempfile.TemporaryDirectory(prefix="cog-growth-art-") as d:
  subprocess.run([sys.executable,str(root/"build_growth.py"),"--out",d],check=True)
  for stem in ["S01-system","S02-site"]:assert sha(Path(d)/(stem+".svg"))==sha(root/(stem+".svg")),stem
 sky=ET.parse(root/"S01-system.svg")
 a,b=[{g.get("data-entity"):g for g in byid(sky,"system-"+str(i)).iter() if g.get("data-entity")} for i in [0,1]]
 assert set(a)=={"S-AI-00","P-ML-01"} and set(b)==set(a)|{"P-CV-02","P-RL-03"}
 for id in a:assert a[id].get("transform")==b[id].get("transform"),id
 assert all(e.get("data-parent")=="S-AI-00" for group in (a,b) for id,e in group.items() if id.startswith("P-"))
 site=ET.parse(root/"S02-site.svg"); plots=[byid(site,"site-state-"+str(i)) for i in range(6)]
 assert all(e.get("data-anchor")=="TERRACE-E17" for e in plots)
 assert [e.get("data-knowledge") for e in plots]==["none"]+["K-ATTN"]*5
 for tree in [sky,site]:
  ids=[e.get("id") for e in tree.iter() if e.get("id")];assert len(set(ids))==len(ids)
  assert not [e for e in tree.iter() if e.tag.split("}")[-1] in ("image","script","foreignObject")]
 print("Rebuilt both SVGs byte-for-byte. Fixed system identity/coordinates, one management star, six matching plot anchors; no embedded scripts or linked media.")
if __name__=="__main__":check(Path(__file__).resolve().parent)

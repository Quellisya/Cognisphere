"""Independent candidate snapshot for D2 proof, plus actual D2 QA scripts."""
from d1_browser_snapshot import freeze as base_freeze,same_candidate,hashes
from b1_browser import ROOT

def freeze():
    manifest=base_freeze()
    manifest["d2EvidenceScripts"]=hashes(list((ROOT/"qa").glob("d2*.py")),ROOT)
    return manifest


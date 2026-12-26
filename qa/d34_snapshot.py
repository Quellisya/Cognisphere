"""Independent same-production D3/D4 candidate snapshot; evidence scripts only."""
from d2_snapshot import freeze as base_freeze,same_candidate,hashes
from b1_browser import ROOT

def freeze():
    manifest=base_freeze()
    manifest["d3EvidenceScripts"]=hashes(list((ROOT/"qa").glob("d3*.py")),ROOT)
    manifest["d4EvidenceScripts"]=hashes(list((ROOT/"qa").glob("d4*.py")),ROOT)
    return manifest


from d34_snapshot import freeze as base_freeze,same_candidate,hashes
from b1_browser import ROOT
def freeze():
    value=base_freeze()
    value["g3ReworkEvidenceScripts"]=hashes(list((ROOT/"qa").glob("g3_rework*.py")),ROOT)
    return value


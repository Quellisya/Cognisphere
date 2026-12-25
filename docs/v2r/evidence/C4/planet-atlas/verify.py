"""CPU contract for the authored C4 concept assets; not actual terrain acceptance."""
import json,hashlib,re
from pathlib import Path
import xml.etree.ElementTree as ET
from build_atlas import FAMILIES,ROOT,PUBLIC,road_samples,thumbnail,page

keys=['temperate-coast','rocky-highland','wetland-archipelago','arid-sandstone','polar-ice','volcanic-geothermal']
assert [f['key'] for f in FAMILIES]==keys
# Ensure geometry itself differs even independent of materials/colors.
for field in ('highlands','roads','section','cloud','centers'):
    assert len({json.dumps(f[field],ensure_ascii=False) for f in FAMILIES})==6,field
assert len({json.dumps([f['global_land'],f.get('global_water',[])]) for f in FAMILIES})==6
assert len({json.dumps([f['topo'],f.get('local_water',[]),f['natural']]) for f in FAMILIES})==6
catalog=json.loads((ROOT/'design-catalog.json').read_text(encoding='utf-8'))
assert catalog['status']=='concept-only'
for i,f in enumerate(FAMILIES):
    assert len(f['centers'])==6
    assert all(road_samples(d) for d in f['roads'])
    for directory,expected in [(ROOT,page(f,i)),(PUBLIC,thumbnail(f,i))]:
        p=directory/(f['key']+'.svg')
        b=p.read_bytes();document=ET.fromstring(b)
        assert b.decode('utf-8')==expected
        assert hashlib.sha256(b).hexdigest()==catalog['sha256'][p.relative_to(ROOT.parents[4]).as_posix()]
        assert all('href' not in a or val.startswith('#') for child in document.iter() for a,val in child.attrib.items())
        assert '<script' not in expected and '<foreignObject' not in expected
        assert f['name'] in expected
print('C4 atlas: six family distinct geometry sets; 12 source-exact local SVGs; deterministic bytes and catalog hashes; no external links or script.')

"""Read-only cross-plate structural checks for A4. Usage: python -B verify_handoff.py.
Visual quality, free flight, permission to distribute, real-user tests and G0 are not asserted.
"""
from pathlib import Path
from xml.etree import ElementTree as E
from PIL import Image
import pymupdf as fitz, json,base64,hashlib,re
D=Path(__file__).resolve().parent.parent
Q='{http://www.w3.org/2000/svg}';H=lambda b:hashlib.sha256(b).hexdigest()
def sign(n): return (n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(sign(c) for c in n))
def scene_id(root,id):return next(e for e in root.iter() if e.get('id')==id)
def main():
    a=E.parse(D/'growth/S02-site.svg').getroot(); b=E.parse(D/'direction/K02-read-the-building.svg').getroot()
    art=next(e.get('href') for e in b.iter(Q+'image') if e.get('href','').startswith('data:image/svg+xml;base64,'))
    s1=scene_id(a,'site-state-3');s2=scene_id(E.fromstring(base64.b64decode(art.split(',',1)[1])),'site-state-3')
    assert s1.get('data-anchor')=='TERRACE-E17' and s1.get('data-knowledge')=='K-ATTN' and sign(s1)==sign(s2)
    print('K02 and S02 share the identical',len(list(s1.iter())),'elements; stable K-ATTN / TERRACE-E17.')
    for stem in ['K01-first-orbit','K02-read-the-building']:
        with Image.open(D/'direction'/(stem+'.png')) as im: assert im.size==(2560,1600); im.verify()
        q=E.parse(D/'direction'/(stem+'.svg')).getroot()
        for el in q.iter():
            for key,val in el.attrib.items():
                if key.endswith('href'): assert val.startswith(('#','data:image/'))
    g=json.loads((D/'generic/model/checks.json').read_text('utf8')); assert g['check']=='PASS' and g['section_to_model_solids_checked']>=13 and g['bevelled_jamb_raycast_confirmed']
    for path,digest in g['relative_file_sha256'].items(): assert H((D/'generic'/path).read_bytes())==digest,path
    l=json.loads((D/'landmark/measurements.json').read_text('utf8'));assert l['anchor']==[0,0,0] and l['sphere_center']==[0,0,55]
    for id,dia,t in [('R01',96,5.8),('R02',73,3.25),('R03',50,2.5)]:
        m=l['rings'][id]['measured']; assert abs(2*m['rmax_m']-dia)<.001 and abs(m['full_axial_width_m']-t)<.001
    assert all(l['views'][n]['projection']=='ORTHO' for n in ['front','side','back','top'])
    assert {l['views'][n]['orthoscale_m'] for n in ['front','side','back','top']}=={138.0}
    city=json.loads((D/'city/linked-concepts.json').read_text('utf8'))
    assert not city['external_libraries'] and city['landmark']['ring_outer_m']==[96,73,50]
    assert city['east_terrace']['site_m']==[225,75,0] and city['east_terrace']['primary_body_wdh_m']==[7.6,4.8,3.86]
    assert city['foldleaf']['origin_m']==[100,-50,0]
    for rel,digest in city['inputs'].items(): assert H((D/rel).read_bytes())==digest,rel
    html=(D/'creator-preview.html').read_text('utf8')
    hashes=re.findall(r'data-source="([^"]+)" data-source-sha256="([0-9a-f]{64})"',html)
    assert len(hashes)==16,len(hashes)
    for rel,digest in hashes: assert H((D/rel).read_bytes())==digest,rel
    with fitz.open(D/'creator-preview.pdf') as book:
        assert len(book)==9
        for p in book:
            assert p.get_images() and len(p.get_text())>65
    for f in sorted(D.glob('*.md')):
        t=f.read_text('utf8')
        for link in re.findall(r'(?<!!)\[[^\]]*\]\(([^)\s]+)\)',t):
            if not link.startswith(('https:','http:','#','mailto:')):
                assert (f.parent/link.split('#')[0]).is_file(),(f.name,link)
    print('2 offline 2560 x 1600 UI plates; 3/3 ring envelopes; 4 registered orthographic views; 13 generic cut solids; 3 city sources exact; all 16 PDF/HTML illustration inputs current; 9 PDF pages; top-level markdown targets OK.')
if __name__=='__main__': main()


"""Synthetic, offline checks for the A5 GLB reader; these are not art acceptance."""
import json, struct, tempfile, unittest
from pathlib import Path
from inspect_glb import inspect

def pack(pos=None, indices=(0,1,2), material=None, node=None, generator='fixture', external=False):
    p=pos or [(0,0,0),(1,0,0),(0,1,0)]
    vb=b''.join(struct.pack('<3f',*v) for v in p)
    ib=b''.join(struct.pack('<H',i) for i in indices); b=vb+ib
    doc={'asset':{'version':'2.0','generator':generator},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'translation':[2.,3.,4.],**(node or {})}],
        'meshes':[{'primitives':[{'attributes':{'POSITION':0},'indices':1,'material':0}]}],'buffers':[{'byteLength':len(b),**({'uri':'unused.bin'} if external else {})}],
        'bufferViews':[{'buffer':0,'byteOffset':0,'byteLength':len(vb)},{'buffer':0,'byteOffset':len(vb),'byteLength':len(ib)}],
        'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3'},{'bufferView':1,'componentType':5123,'count':3,'type':'SCALAR'}],
        'materials':[material or {'name':'paint'}]}
    j=json.dumps(doc).encode();j+=b' '*((-len(j))%4);b+=b'\0'*((-len(b))%4)
    return struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b

class ReaderTests(unittest.TestCase):
    def read(self,bytes_):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.glb';p.write_bytes(bytes_);return inspect(p)
    def test_world_transform(self):
        d=self.read(pack());self.assertEqual(d['activeMeshBoundsGLTFm'],{'min':[2.,3.,4.],'max':[3.,4.,4.]});self.assertEqual(d['drawnInstanceTriangles'],1);self.assertEqual(d['materialsBoundByGeometry'],1)
    def test_no_change_in_geometry_when_generator_label_changes(self):
        a=self.read(pack());b=self.read(pack(generator='other'));self.assertNotEqual(a['sha256'],b['sha256']);self.assertEqual(a['decodedSceneSha256'],b['decodedSceneSha256'])
    def test_geometry_material_and_pivot_change_detected(self):
        a=self.read(pack())['decodedSceneSha256']
        for b in [pack(pos=[(0,0,0),(2,0,0),(0,1,0)]),pack(material={'name':'paint','pbrMetallicRoughness':{'roughnessFactor':.4}}),pack(node={'translation':[2,4,4]})]:
            self.assertNotEqual(a,self.read(b)['decodedSceneSha256'])
    def test_bad_index_and_external_dependency_rejected(self):
        for b in [pack(indices=(0,1,6)),pack(external=True)]:
            with self.assertRaises(ValueError):self.read(b)
    def test_truncated_container_rejected(self):
        with self.assertRaises(ValueError):self.read(pack()[:-1])
if __name__=='__main__':unittest.main()

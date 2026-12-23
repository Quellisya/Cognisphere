"""Lightweight loopback/data-contract test; this does NOT replace GPU geometry, art, or creator review."""
import hashlib, http.client, json, struct, threading, unittest
from serve import HERE,server
class ViewerContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv=server(HERE.parent,0,fixture=True);threading.Thread(target=cls.srv.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):cls.srv.shutdown();cls.srv.server_close()
    def get(self,path):
        c=http.client.HTTPConnection('127.0.0.1',self.srv.server_port,timeout=2)
        try:
            c.request('GET',path);r=c.getresponse();return r.status,dict(r.getheaders()),r.read()
        finally:c.close()
    def test_static_files_are_local_and_named(self):
        st,h,b=self.get('/');self.assertEqual(st,200);self.assertIn("script-src 'self'",h['Content-Security-Policy'])
        self.assertIn(b'studio.js',b);self.assertNotIn(b'<img',b);self.assertNotIn(b'<video',b)
        for path in ('/studio.js','/vendor/three.r187.js','/studio.css'):
            st,h,bytes_=self.get(path);self.assertEqual(st,200);self.assertEqual(int(h['Content-Length']),len(bytes_))
        self.assertEqual(self.get('/not-a-viewer-asset')[0],404)
    def test_explicit_fixture_is_not_published_artwork(self):
        st,h,b=self.get('/catalog.json');self.assertEqual(st,200);catalog=json.loads(b);self.assertIs(catalog['fixture'],True)
        self.assertEqual([a['id'] for a in catalog['assets']],['fixture-0','fixture-1'])
        for item in catalog['assets']:
            st,h,blob=self.get(item['url']);self.assertEqual(st,200);self.assertEqual(h['Content-Type'],'model/gltf-binary');self.assertEqual(hashlib.sha256(blob).hexdigest(),item['sha256'])
            tag,ver,n=struct.unpack_from('<4sII',blob,0);self.assertEqual((tag,ver,n),(b'glTF',2,len(blob)))
            ln,kind=struct.unpack_from('<I4s',blob,12);self.assertEqual(kind,b'JSON');gltf=json.loads(blob[20:20+ln]);self.assertNotIn('uri',gltf['buffers'][0]);self.assertTrue(gltf['meshes'][0]['primitives'])
if __name__=='__main__':unittest.main(verbosity=2)

import http.client
import unittest
from urllib.parse import urlsplit
from serve import serving,ENTRY,allowed

class LocalOnly(unittest.TestCase):
    def test_scoped_documents(self):
        with serving() as base:
            u=urlsplit(base);c=http.client.HTTPConnection(u.hostname,u.port,timeout=4)
            try:
                for p in [ENTRY,'/docs/v2r/evidence/A10/runtime/main.mjs','/docs/v2r/evidence/A10/relations/relations.mjs',
                     '/docs/v2r/evidence/A8/runtime/backend.mjs','/docs/v2r/evidence/A7/celestial/ml-planet.glb']:
                    c.request('GET',p);r=c.getresponse();self.assertEqual(r.status,200,p)
                    self.assertIn("connect-src 'self' blob:",r.getheader('Content-Security-Policy'))
                    self.assertIn('microphone=()',r.getheader('Permissions-Policy'));r.read()
            finally:c.close()
    def test_write_evidence_source_rejected(self):
        self.assertIsNone(allowed('/docs/v2r/evidence/A10/runtime/capture.py'))
        self.assertIsNone(allowed('/docs/v2r/evidence/A10/runtime/results/x/image.png'))
        self.assertIsNone(allowed('/docs/v2r/evidence/A10/../A8/terrain/terrain.mjs'))
        with serving() as base:
            u=urlsplit(base);c=http.client.HTTPConnection(u.hostname,u.port,timeout=4)
            try:
                c.request('POST',ENTRY,body='isolated');r=c.getresponse();self.assertGreaterEqual(r.status,400);r.read()
            finally:c.close()
if __name__=='__main__':unittest.main()

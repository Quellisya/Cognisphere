import urllib.error,urllib.request,unittest
from pathlib import Path
from serve import allowed,serving,HERE
class TestA8Server(unittest.TestCase):
    def test_allowlist(self):
        self.assertEqual(allowed('/'),HERE/'index.html')
        self.assertTrue(allowed('/docs/v2r/evidence/A8/flight/flight.mjs').is_file())
        self.assertTrue(allowed('/docs/v2r/evidence/A7/landmark/meridian-court.glb').is_file())
        for path in ('/docs/v2r/evidence/A8/runtime/capture.py','/docs/v2r/evidence/A8/runtime/results/webgpu-descent-01/V03-orbit.png',
          '/docs/v2r/evidence/A7/landmark/meridian-court.blend','/docs/v2r/evidence/A8/runtime/%2e%2e/report.md',
          '/docs/v2r/evidence/A8/runtime/%5c..','/.git/config'):
            self.assertIsNone(allowed(path),path)
    def test_http_loopback_script_header_and_write_denial(self):
        with serving() as base:
            self.assertTrue(base.startswith('http://127.0.0.1:'))
            u=base+'/docs/v2r/evidence/A8/runtime/main.mjs'
            client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with client.open(u,timeout=4) as r:
                self.assertEqual(r.status,200);self.assertEqual(r.headers['X-Content-Type-Options'],'nosniff')
                self.assertIn("connect-src 'self' blob:",r.headers['Content-Security-Policy'])
                self.assertNotIn(chr(65533),r.read().decode('utf-8'))
            with self.assertRaises(urllib.error.HTTPError) as bad:client.open(urllib.request.Request(u,method='POST',data=b''),timeout=4)
            self.assertEqual(bad.exception.code,501);bad.exception.close()
if __name__=='__main__':unittest.main()

"""Verify no application DB, secrets or outside writes are served."""
import unittest
from urllib import request,error
from serve import allowed,serving
class ServerTests(unittest.TestCase):
    def test_local_read_allowlist_and_product_boundary(self):
        self.assertTrue(allowed('/docs/v2r/evidence/A9/runtime/index.html'))
        self.assertTrue(allowed('/docs/v2r/evidence/A9/growth/growth.mjs'))
        for item in ('/.git/config','/docs/v2r/PROGRESS.md','/docs/v2r/evidence/A9/runtime/capture.py','/docs/v2r/evidence/A9/runtime/results/test/capture.json','/docs/v2r/evidence/A9/../A8/runtime/main.mjs','/docs/v2r/evidence/A9/../../AGENTS.md','/api/workspaces','/docs/v2r/evidence/A9/%2e%2e/A8/runtime/main.mjs'):
            self.assertIsNone(allowed(item),item)
    def test_native_loopback_and_http_writes_refused(self):
        with serving() as base:
            with request.urlopen(base+'/') as r:
                self.assertEqual(r.status,200)
                self.assertIn('frame-ancestors',r.headers['Content-Security-Policy'])
            for method in ('POST','PUT','DELETE','PATCH'):
                with self.assertRaises(error.HTTPError) as cm:
                    request.urlopen(request.Request(base+'/',method=method))
                self.assertIn(cm.exception.code,(403,405,501))
                cm.exception.close()
if __name__=='__main__': unittest.main()

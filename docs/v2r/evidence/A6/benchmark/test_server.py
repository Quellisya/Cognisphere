import unittest
from serve import allowed,REPO
class LocalOnly(unittest.TestCase):
 def test_home_and_module(self):
  self.assertEqual(allowed('/').name,'index.html');self.assertTrue(allowed('/docs/v2r/evidence/A6/benchmark/shared.mjs'))
 def test_frozen_art_only(self):
  self.assertTrue(allowed('/docs/v2r/evidence/A5/landmark/landmark-junction.glb'))
  for p in ('/docs/v2r/evidence/A5/landmark/meridian-junction-high.blend','/docs/v2r/PROGRESS.md','/.git/config','/docs/v2r/evidence/A6/benchmark/%2e%2e/%2e%2e/file.js','/docs/v2r/evidence/A6/benchmark/serve.py','/docs/v2r/evidence/A6/results/private.json','/docs/v2r/evidence/A6/benchmark/a%5cb.js'):
   self.assertIsNone(allowed(p),p)
if __name__=='__main__':unittest.main()

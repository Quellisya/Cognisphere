"""Tests for independent metre-scale world rays. No image/scene is used as an oracle."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from first_surface import hit
from test_inspect_glb import pack
class SurfaceTests(unittest.TestCase):
    def test_first_surface_in_world_not_origin(self):
        with TemporaryDirectory() as t:
            f=Path(t)/'a.glb';f.write_bytes(pack());r=hit(f,[2.2,3.2,8],[2.2,3.2,0]);self.assertAlmostEqual(r['distanceM'],4,8);self.assertEqual(r['hitGLTFm'],[2.2,3.2,4.]);self.assertEqual(r['material'],'paint')
            with self.assertRaises(ValueError):hit(f,[7,8,8],[7,8,0])
if __name__=='__main__':unittest.main()

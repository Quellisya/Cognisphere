"""CPU only. Smoke the exact user's HTTP entry point, read-only scope and local module closure."""
import importlib.util
import re
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g0_server", here/"serve.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class ServerContract(unittest.TestCase):
    def test_http_reads_and_local_module_closure(self):
        with mod.serving() as base:
            with urlopen(base + "/") as answer:
                html = answer.read().decode()
                self.assertEqual(answer.status, 200)
                self.assertIn("connect-src 'self' blob:", answer.headers["Content-Security-Policy"])
                self.assertIn("camera=()", answer.headers["Permissions-Policy"])
            self.assertIn('id="scale-scene"', html)
            self.assertIn("data-scale-learning", html)
            entries = re.findall(r'(?:href|src)="((?!data:)[^"]+?\.(?:mjs|css))"', html)
            self.assertEqual(len(entries), 7)
            seen = set()
            head = base + mod.ENTRY
            remaining = [urljoin(head, p) for p in entries]
            while remaining:
                uri = remaining.pop()
                if uri in seen:
                    continue
                self.assertTrue(uri.startswith(base + "/docs/v2r/evidence/"), uri)
                seen.add(uri)
                if "/vendor/" in uri:continue
                with urlopen(uri) as response:
                    self.assertEqual(response.status, 200)
                    text = response.read().decode()
                if uri.endswith(".css"):continue
                # Static source closure only; dynamic texture/glTF branches are browser evidence.
                names = re.findall(r'(?:\bfrom\s*|\bimport\(\s*|\bnew URL\(\s*)[\'"]([.][^\'"]+\.mjs)[\'"]', text)
                remaining.extend(urljoin(uri, name) for name in names)
            self.assertGreater(len(seen), 20)
    def test_rejects_http_writes_private_and_rebinding(self):
        with mod.serving() as base:
            for path in ("/README.md", "/docs/v2r/evidence/G0-scale/runtime/serve.py",
                         "/docs/v2r/evidence/G0-scale/contract/registry.test.mjs",
                         "/docs/v2r/evidence/G0-scale/runtime/%2e%2e/%2e%2e/A2/report.md"):
                with self.assertRaises(HTTPError) as ex:
                    urlopen(base + path)
                self.assertEqual(ex.exception.code, 404)
            with self.assertRaises(HTTPError) as ex:urlopen(Request(base + "/", method="POST", data=b"x"))
            self.assertEqual(ex.exception.code, 405)
            with self.assertRaises(HTTPError) as ex:urlopen(Request(base + "/", headers={"Host":"public.example:8143"}))
            self.assertEqual(ex.exception.code, 400)
if __name__ == "__main__":
    unittest.main(verbosity=2)


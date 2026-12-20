"""Public HTTP contracts, using a disposable application instance and synthetic content."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from urllib.parse import quote


class PublicImport(TestCase):
    def test_import_preview_reimport_and_rename(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, COGNISPHERE_HOME=str(Path(folder)/"settings")):
            import server
            from fastapi.testclient import TestClient
            path = str(Path(folder)/"universe")
            headers = {"Origin":"http://127.0.0.1:8765", "X-Session":server.token, "X-Workspace":quote(path)}
            with TestClient(server.app, base_url="http://127.0.0.1", headers=headers) as api:
                def ok(response):
                    self.assertEqual(response.status_code, 200, response.text)
                    return response.json()
                ok(api.post("/api/workspace",json={"name":"Test","path":path}))
                payload = {"selected":["1"],"template":{"format":"cognisphere.public.v1",
                    "nodes":[dict(id="1",kind="天体",parent="",name="Synthetic concept")],"resources":[],"routes":[]}}
                url = "/api/v1/public-template/"
                ok(api.post(url+"preview",json=payload))
                self.assertEqual(ok(api.get("/api/v1/chronicle")), [])
                for added in (1,0):
                    self.assertEqual(ok(api.post(url+"import",json=payload))["added"],added)
                body, = ok(api.get("/api/session"))["bodies"]
                change, = ok(api.get("/api/v1/chronicle"))
                self.assertEqual((change["before"],change["after"]), (None,body))
                self.assertEqual(ok(api.get("/api/v1/contributions")), [])
                # A real verification is simulated at its provider boundary; only it can award credit.
                evidence = dict(node=body["id"],explanation="synthetic evidence", endpoint="http://127.0.0.1:11434/v1",model="fixture")
                with patch("contributions.complete",return_value={"reply":'{"valid":true,"supported":true}'}):
                    ok(api.post("/api/v1/contributions",json=evidence))
                    ok(api.put("/api/bodies",params={"path":path},json=[dict(body,name="Renamed synthetic")]))
                    self.assertEqual(api.post("/api/v1/contributions",json=evidence).status_code,409)


if __name__ == "__main__":
    main()

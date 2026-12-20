"""Public API migration regression; all application state is disposable."""
import io
import json
import os
import sqlite3
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from uuid import uuid4

class Migration(TestCase):
    def test_transfer(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            os.environ["COGNISPHERE_HOME"]=str(root/"settings")
            import server
            from fastapi.testclient import TestClient
            client=TestClient(server.app, base_url="http://127.0.0.1")
            headers={"Origin":"http://127.0.0.1:8765","X-Session":server.token}
            def post(url, **kw):
                return client.post(url,headers=headers|kw.pop("headers",{}),**kw)
            def ok(r):
                self.assertEqual(r.status_code,200,r.text)
                return r.json()
            source=root/"original"
            ok(post("/api/workspace",json={"name":"Transfer","path":str(source)}))
            def capture(body):
                return ok(post("/api/v1/capture",headers={"Idempotency-Key":str(uuid4())},json={"body":body,"source":"fixture"}))["id"]
            a,b=capture("first note"),capture("second note")
            link={"node":a,"target":b,"kind":"对比"}
            ok(client.put("/api/v1/links",headers=headers|{"X-Revision":"0"},json=link))
            resource="/api/v1/resources/"+a
            ok(post(resource+"?save=true",headers={"X-Source":"sample.txt","Content-Type":"application/octet-stream"},content=b"attached sample"))
            client.get("/api/v1/weekly?zone=UTC")
            # A dated fixture stands in for a previous week's independently earned award.
            prior=datetime.now(timezone.utc)-timedelta(days=8)
            with sqlite3.connect(source/"database/cognisphere.db") as db:
                db.execute("INSERT INTO contributions VALUES (?,?)",("fixture-award",json.dumps({"kind":"M","raw":2,"at":prior.isoformat()})))
            db.close()
            (root/"settings"/"credentials.json").write_text("SECRET-52")
            (source/"api-key.txt").write_text("SECRET-52")
            urls=["/api/v1/notes","/api/v1/links","/api/v1/contributions","/api/v1/weekly?zone=UTC"]
            expected=[ok(client.get(url)) for url in urls]
            self.assertGreater(expected[-1]["lifetime"],0)
            package=post("/api/v1/backup")
            self.assertEqual(package.status_code,200)
            with zipfile.ZipFile(io.BytesIO(package.content)) as z:
                manifest=json.loads(z.read("manifest.json"))
                self.assertEqual(manifest["attachments"][0]["node"],a)
                self.assertEqual(manifest["attachments"][0]["original_sha256"],__import__("hashlib").sha256(b"attached sample").hexdigest())
                self.assertFalse(any(b"SECRET-52" in z.read(n) for n in z.namelist()))
                damaged=io.BytesIO()
                with zipfile.ZipFile(damaged,"w") as bad:
                    for n in z.namelist():
                        bad.writestr(n,z.read(n)+(b"tampered" if n.endswith(".md") else b""))
            def load(content,dest):
                return post("/api/v1/restore",content=content,params={"destination":str(dest)})
            import portable
            from unittest.mock import patch
            # Exactly the unpacked size fits; one fewer byte may not be exported.
            with zipfile.ZipFile(io.BytesIO(package.content)) as reference:
                unpacked=sum(item.file_size for item in reference.infolist())
            with patch.object(portable,"LIMIT",unpacked-1):
                self.assertEqual(post("/api/v1/backup").status_code,409)
            with patch.object(portable,"LIMIT",unpacked):
                exact=post("/api/v1/backup")
                self.assertEqual(exact.status_code,200)
                ok(load(exact.content,root/"exact"))
            for i in range(2):
                dest=root/f"fresh-{i}"
                ok(load(package.content,dest))
                self.assertEqual(ok(client.get("/api/session"))["workspace"]["path"],str(dest))
                self.assertEqual([ok(client.get(url)) for url in urls],expected)
                self.assertEqual(ok(post(resource))["items"],[{"source":"sample.txt","body":"attached sample"}])
                self.assertEqual(load(package.content,dest).status_code,422)
            # A locked settings pointer must not disguise a fully restored copy as invalid.
            recovered=root/"recovered"
            with patch.object(Path,"replace",side_effect=PermissionError("pointer locked")):
                pending=load(package.content,recovered)
            self.assertEqual(pending.status_code,409)
            self.assertEqual(pending.json()["detail"]["restored_path"],str(recovered))
            self.assertTrue((recovered/"universe.json").is_file())
            self.assertEqual(load(damaged.getvalue(),root/"broken").status_code,422)
            self.assertFalse((root/"broken").exists())
            self.assertEqual(ok(client.get("/api/session"))["workspace"]["path"],str(dest))
            self.assertEqual(ok(client.get(urls[0])),expected[0])

if __name__=="__main__": main()

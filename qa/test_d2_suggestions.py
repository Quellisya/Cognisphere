import sqlite3
import unittest
from fastapi import HTTPException
import d2_suggestions as s


class SuggestionTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:",isolation_level=None)
        self.clock=1000
        self.live=True
        self.endpoints=[dict(id="knowledge:a",noteId="note-a",title="A",planetIds=["p"]),
                        dict(id="knowledge:b",noteId="note-b",title="B",planetIds=["q"])]
        self.f=dict(kind="cross-domain-reference",endpointIds=["knowledge:b","knowledge:a"],
                    claim="引用需复核",conditions="源A→B",reason="真实引用",sourceVersions={"note-a":"a"*64,"note-b":"b"*64},
                    evidence=[dict(noteId="note-a",sourceVersion="a"*64,offset=10,length=12)])
        self.ledger=s.Ledger(self.conn,lambda f,scope:(self.live,self.endpoints,"撤回访问"),now=lambda:self.clock)
    def tearDown(self):
        self.conn.close()
    def assertReject(self,fn):
        with self.assertRaises(HTTPException) as cm:fn()
        self.assertEqual(cm.exception.status_code,409)
    def test_stable_id_scope_source_cas_and_ignore(self):
        a=self.ledger.ingest(self.f,{"epoch":1})
        b=self.ledger.ingest({**self.f,"endpointIds":list(reversed(self.f["endpointIds"]))},{"epoch":1})
        self.assertEqual((a["id"],a["revision"]),(b["id"],b["revision"]))
        ignored=self.ledger.state(a["id"],a["revision"],"ignore")
        self.assertEqual(ignored["status"],"ignored")
        self.assertEqual(self.ledger.ingest(self.f,{"epoch":1})["status"],"ignored")
        self.assertReject(lambda:self.ledger.state(a["id"],a["revision"],"restore"))
        c=self.ledger.state(a["id"],ignored["revision"],"restore")
        self.assertEqual(c["status"],"pending")
        binding,_=self.ledger.preview_binding(c["id"],c["revision"])
        self.ledger.bind(binding,"proposal-a","fingerprint-a")
        self.assertTrue(self.ledger.guard(binding,"proposal-a","fingerprint-a"))
        self.ledger.bind(binding,"proposal-b","fingerprint-b")
        self.assertReject(lambda:self.ledger.guard(binding,"proposal-a","fingerprint-a"))
        changed={**self.f,"sourceVersions":{**self.f["sourceVersions"],"note-a":"c"*64}}
        new=self.ledger.ingest(changed,{"epoch":2})
        self.assertEqual(new["id"],a["id"])
        self.assertGreater(new["revision"],c["revision"])
        self.assertReject(lambda:self.ledger.guard(binding,"proposal-b","fingerprint-b"))

    def test_revoke_then_restore_does_not_renew_previous_approval(self):
        item=self.ledger.ingest(self.f,{"epoch":1})
        binding,_=self.ledger.preview_binding(item["id"],item["revision"])
        self.ledger.bind(binding,"p","fx")
        self.live=False
        q=self.ledger.query(id=item["id"])["items"][0]
        self.assertEqual((q["status"],q["endpoints"],q["evidence"]),("expired",[],[]))
        self.assertNotIn("A",q["claim"])
        self.assertReject(lambda:self.ledger.guard(binding,"p","fx"))
        self.live=True
        self.assertReject(lambda:self.ledger.guard(binding,"p","fx"))
        self.assertEqual(self.ledger.ingest(self.f,{"epoch":1})["status"],"expired")
        renewed=self.ledger.ingest(self.f,{"epoch":2})
        self.assertEqual(renewed["status"],"pending")
        self.assertReject(lambda:self.ledger.guard(binding,"p","fx"))

    def test_snooze_expiry_and_candidate_pointers(self):
        a=self.ledger.ingest(self.f,{"epoch":1})
        b=self.ledger.state(a["id"],a["revision"],"snooze",2000)
        self.assertEqual(b["status"],"snoozed")
        self.assertEqual(self.ledger.ingest(self.f,{"epoch":1})["revision"],b["revision"])
        self.clock=2001
        c=self.ledger.query(id=a["id"])["items"][0]
        self.assertEqual(c["status"],"pending")
        self.assertReject(lambda:self.ledger.preview_binding(a["id"],b["revision"]))
        self.clock+=s.TTL
        self.assertEqual(self.ledger.query(id=a["id"])["items"][0]["status"],"expired")
        self.assertEqual(self.ledger.ingest(self.f,{"epoch":1})["status"],"expired")
        self.assertNotIn("body",s.clean_finding({**self.f,"details":{"body":"secret","visible":True}})["details"])

    def test_bounded_page_and_receipt_idempotent_mark(self):
        for i in range(30):self.ledger.ingest({**self.f,"claim":str(i)},{"epoch":1})
        q=self.ledger.query(kind="cross-domain-reference",endpointId="knowledge:a",limit=4)
        self.assertEqual(q["total"],30);self.assertEqual(len(q["items"]),4)
        r=self.ledger.query(kind="cross-domain-reference",endpointId="knowledge:a",cursor=q["nextCursor"],limit=4)
        self.assertFalse(set(x["id"] for x in q["items"])&set(x["id"] for x in r["items"]))
        a=q["items"][0]
        binding,_=self.ledger.preview_binding(a["id"],a["revision"])
        self.ledger.bind(binding,"p","fx")
        self.ledger.committed(binding,"p","fx")
        self.ledger.committed(binding,"p","fx")
        self.assertEqual(self.ledger.query(id=a["id"])["items"][0]["status"],"reviewed")
        self.assertReject(lambda:self.ledger.guard(binding,"p","fx"))

if __name__=="__main__":
    unittest.main()

import csv
import json
import unittest
from io import StringIO
from chronicle import export_revision

class ExportTest(unittest.TestCase):
    def test_all_formats_keep_selected_revision_and_unrounded_values(self):
        snapshot = dict(start="2026-12-07", revision=2, dp=2.345678, timezone="UTC", formula_version="dp-v1",
                        components={"M": {"raw": 0.5, "points": 2.345678}}, event_ids=["award1"])
        self.assertEqual(json.loads(export_revision(snapshot, "json")), snapshot)
        row = next(csv.DictReader(StringIO(export_revision(snapshot, "csv"))))
        self.assertEqual((row["revision"],row["dp"],row["M.raw"]),("2","2.345678","0.5"))
        md = export_revision(snapshot,"md")
        for token in ("2026-12-07","2.345678","dp-v1","award1"):
            self.assertIn(token,md)


class ReplayTest(unittest.TestCase):
    def test_replay_records_both_versions_even_after_removal(self):
        import chronicle
        from sqlalchemy import create_engine
        with create_engine("sqlite://").begin() as db:
            old={"id":"b","name":"Old"}
            new={"id":"b","name":"New"}
            chronicle.capture(db,"sky",[],[old])
            chronicle.capture(db,"sky",[old],[new])
            chronicle.capture(db,"sky",[new],[])
            history=chronicle.changes(db)
            self.assertEqual([(h["before"],h["after"]) for h in history], [(new,None),(old,new),(None,old)])
            self.assertTrue(all(h["at"] and h["object_id"]=="b" for h in history))

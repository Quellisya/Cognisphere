import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

class PublicTemplateTest(TestCase):
    def test_selected_public_branch_only(self):
        from public_sharing import export_template
        sky = [dict(id="private-owner", name="Math", kind="星系", parent="", x=10, y=20, color="#88ccff", form="星云", body="PRIVATE_NOTE"),
               dict(id="other", name="Unselected", kind="天体", parent="", x=20, y=10, color="#ffbb55", form="自动")]
        result = export_template(sky,["private-owner"],True,[],[])
        data = json.dumps(result, ensure_ascii=False)
        for secret in ("PRIVATE_NOTE","private-owner","Unselected"):
            self.assertNotIn(secret,data)
        self.assertEqual(result["nodes"][0]["name"],"Math")

if __name__ == "__main__":
    main()

class ImportTest(TestCase):
    def test_branch_merge_duplicate_no_award(self):
        from public_sharing import export_template, import_plan
        sky = [dict(id="a",name="A",kind="星系",parent=""),dict(id="b",name="B",kind="天体",parent="a"),dict(id="c",name="C",kind="星系",parent="")]
        package=export_template(sky,["a","c"],False,[("b","ISBN:9780262033848")],[("a","b")])
        fresh,refs,routes,dupes=import_plan([],package,["1"])
        self.assertEqual([i["name"] for i in fresh],["A","B"])
        self.assertEqual(refs,[(fresh[1]["id"],"ISBN:9780262033848")])
        self.assertEqual(routes,[(fresh[0]["id"],fresh[1]["id"])])
        self.assertEqual(import_plan(fresh,package,["1"])[3],["A","B"])
        package["nodes"][0]["score"]=100
        with self.assertRaises(ValueError):
            import_plan([],package,["1"])

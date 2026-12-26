"""E2 deterministic recommendation and provenance regressions (no providers)."""
from pathlib import Path
import sys
import unittest
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from e2_resource_catalog import CATALOG, CATALOG_BY_ID
from e2_resource_match import recommend


def _ids(rows):
    return [row["resourceId"] for row in rows]


def _indexed(rows):
    return {row["resourceId"]: row for row in rows}


def _prereq(uid, title, status, **more):
    return {"knowledgeId": uid, "title": title, "status": status, **more}


class E2ResourceRecommendation(unittest.TestCase):
    def test_actual_topics_keep_exam_and_project_distinct(self):
        exam = recommend(knowledge_title="高速缓存和分块矩阵转置", goal_title="CS:APP 期末复习",
                         goal_purpose="exam", gap_labels=("解释分块转置对未命中的影响",))
        practice = recommend(knowledge_title="图像分类数据标签、训练/验证拆分及过拟合",
                             goal_title="TensorFlow 图像分类实践", goal_purpose="practice",
                             gap_labels=("训练与验证划分",))
        self.assertIn("csapp3e-cache-lab-b", _ids(exam))
        self.assertIn("tf-image-classification-zh", _ids(practice))
        self.assertIn("tf-load-images-zh", _ids(practice))
        self.assertTrue(set(_ids(exam)).isdisjoint(_ids(practice)))
        self.assertIn("核验待补项", _indexed(exam)["csapp3e-cache-lab-b"]["recommendationReason"])

    def test_purpose_changes_priorities_without_inventing_an_assessment(self):
        kwargs = dict(knowledge_title="高速缓存", goal_title="CSAPP",
                      gap_labels=("解释局部性",))
        exam = recommend(**kwargs, goal_purpose="exam")
        project = recommend(**kwargs, goal_purpose="practice")
        self.assertEqual(exam[0]["resourceId"], "csapp3e-memory-text")
        self.assertEqual(project[0]["resourceId"], "csapp3e-cache-lab-b")
        self.assertIn("备考参考", exam[0]["recommendationReason"])
        self.assertIn("项目实践参考", project[0]["recommendationReason"])
        self.assertEqual("unknown", exam[0]["prerequisiteState"])
        self.assertNotIn("checkedAt", exam[0])
        self.assertNotIn("linkStatus", exam[0])

    def test_combinatorial_filters_and_empty_no_fallback(self):
        rows = recommend(knowledge_title="TensorFlow 图像分类及训练验证拆分",
                         goal_purpose="practice", language="zh", fee="free",
                         difficulty="beginner", prerequisite="unknown")
        self.assertEqual(["tf-image-classification-zh"], _ids(rows))
        for row in rows:
            self.assertEqual(("zh", "free", "beginner", "unknown"),
                             tuple(row[k] for k in ("language", "fee", "difficulty", "prerequisiteState")))
        self.assertEqual(recommend(knowledge_title="TensorFlow 图像分类", language="zh", fee="paid"), [])
        self.assertEqual(recommend(knowledge_title="高速缓存", difficulty="impossible"), [])
        self.assertEqual(recommend(knowledge_title="高速缓存", limit=True), [])
        paid = recommend(knowledge_title="高速缓存", language="en", fee="paid")
        self.assertEqual(["csapp3e-memory-text"], _ids(paid))
        self.assertIn("不代表正文免费", paid[0]["recommendationReason"])

    def test_actual_prerequisite_ids_support_readiness_and_show_gaps(self):
        confirmed = [
            _prereq("k-arrays", "C 数组索引", "verified"),
            _prereq("k-locality", "空间局部性", "verified"),
        ]
        kwargs = dict(knowledge_title="分块矩阵转置", prerequisites=confirmed)
        ready = recommend(**kwargs, prerequisite="ready")
        self.assertEqual(["csapp3e-cache-lab-b"], _ids(ready))
        self.assertEqual({"k-arrays", "k-locality"}, {row["knowledgeId"] for row in ready[0]["prerequisites"]})
        self.assertEqual([], recommend(**kwargs, prerequisite="gap"))
        gap_rows = recommend(knowledge_title="图像分类及过拟合",
                             prerequisites=[_prereq("k-validation", "训练/验证切分", "pending")],
                             prerequisite="gap")
        self.assertEqual(["tf-overfit-zh"], _ids(gap_rows))
        self.assertEqual("pending", gap_rows[0]["prerequisites"][0]["status"])

    def test_candidates_and_unrelated_records_cannot_qualify(self):
        rows = recommend(
            knowledge_title="分块矩阵转置",
            prerequisites=(
                _prereq("k-candidate", "空间局部性", "verified", relationStatus="candidate"),
                _prereq("k-hidden", "空间局部性", "verified", visible=False),
                _prereq("k-other", "过拟合", "pending", confirmed=False),
                _prereq("k-noneffective", "C 数组索引", "verified", effective=False),
                _prereq("k-arrays", "C 数组索引", "verified"),
                _prereq("k-alias", "Python 列表", "verified"),
            ))
        self.assertEqual(["csapp3e-cache-lab-b"], _ids(rows))
        self.assertEqual("unknown", rows[0]["prerequisiteState"])
        self.assertEqual(["k-arrays"], [r["knowledgeId"] for r in rows[0]["prerequisites"]])

    def test_missing_prerequisite_offers_resource_without_false_completion(self):
        rows = recommend(knowledge_title="高速缓存", goal_purpose="exam",
                         prerequisites=[_prereq("k-arrays", "C 数组索引", "not-met")])
        bridge = _indexed(rows)["gnu-c-array-index"]
        self.assertIn("正式前置有待核验项", bridge["recommendationReason"])
        self.assertEqual("none", bridge["prerequisiteState"])
        dependent = _indexed(rows)["csapp3e-cache-lab-a"]
        self.assertEqual("gap", dependent["prerequisiteState"])
        self.assertEqual("k-arrays", dependent["prerequisites"][0]["knowledgeId"])

    def test_conflicting_duplicate_prerequisite_is_unknown_not_verified(self):
        rows = recommend(knowledge_title="分块矩阵转置", prerequisites=[
            _prereq("k1", "C 数组索引", "verified"),
            _prereq("k1", "C 数组索引", "pending"),
            _prereq("k2", "空间局部性", "verified"),
        ])
        self.assertEqual("unknown", rows[0]["prerequisiteState"])
        self.assertEqual(["k2"], [row["knowledgeId"] for row in rows[0]["prerequisites"]])

    def test_unrelated_active_goal_cannot_drive_unknown_or_foreign_node(self):
        self.assertEqual([], recommend(knowledge_title="园艺土壤酸碱度", goal_title="CSAPP 缓存期末",
                                       goal_purpose="exam"))
        self.assertEqual([], recommend(knowledge_title="uncached wildlife listing"))
        rows = recommend(knowledge_title="分块矩阵转置", goal_title="TensorFlow 图像分类",
                         gap_labels=("过拟合", "TensorFlow 输入流水线"))
        self.assertEqual(["csapp3e-cache-lab-b"], _ids(rows))
        self.assertNotIn("核验待补项", rows[0]["recommendationReason"])
        self.assertIn("tf-image-classification-zh",
                      _ids(recommend(knowledge_title="", goal_title="TensorFlow 图像分类")))

    def test_normalization_stability_and_reason_does_not_echo_private_labels(self):
        options = dict(knowledge_title="ＣＳ：ＡＰＰ · 高速缓存组相联",
                       goal_purpose="exam,practice",
                       gap_labels=("组索引 (E2 synthetic private marker)",))
        first = recommend(**options)
        self.assertTrue(first)
        self.assertEqual(first, recommend(**options))
        self.assertNotIn("synthetic private marker", str(first))
        self.assertIn("缓存地址划分", first[0]["recommendationReason"])
        self.assertEqual(_ids(first[:1]), _ids(recommend(**options, limit=1)))

    def test_publisher_metadata_is_immutable_and_not_a_link_verification(self):
        self.assertEqual(len(CATALOG), len(CATALOG_BY_ID))
        self.assertEqual(set(_ids(CATALOG)), set(CATALOG_BY_ID))
        hosts = {"csapp.cs.cmu.edu", "www.pearson.com", "www.gnu.org",
                 "www.tensorflow.org", "docs.python.org", "developer.mozilla.org"}
        for item in CATALOG:
            url = urlsplit(item["url"])
            self.assertEqual(url.scheme, "https")
            self.assertIn(url.hostname, hosts)
            self.assertIsNone(url.username)
            self.assertIsNone(url.password)
            for key in ("resourceId", "title", "chapter", "publisher", "site", "description"):
                self.assertTrue(item[key], key)
            for key in ("linkStatus", "checkedAt", "learned", "score", "reward"):
                self.assertNotIn(key, item)
        with self.assertRaises(TypeError):
            CATALOG_BY_ID["csapp3e-cache-lab-b"]["url"] = "https://invalid.example/"


if __name__ == "__main__":
    unittest.main(verbosity=2)


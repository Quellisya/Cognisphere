"""R9–R11 deterministic component acceptance with explicitly chosen weights.

Fixtures are synthetic confirmed-rule/current-receipt inputs to the pure helper;
production authority and explicit mutation confirmation belong to E5 domain QA.
"""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from e5_mastery import aggregate, exploration, knowledge_score


def proof(value):return sha256(value.encode()).hexdigest()


def rule(cid,weight):return dict(criterionId=cid,weight=weight,reason="Explicit fixture importance")


def observation(uid,key,score,**updates):
    row=dict(criterionId=key,receiptId=f"{uid}:{key}:receipt",evidenceFingerprint=proof(f"{uid}:{key}:actual"),score=score,maxScore=4,state="verified",taskId=f"{uid}:task",criterionIndex=0,passed=score>=3)
    row.update(updates);return row


def importance(uid,weight):return dict(knowledgeId=uid,weight=weight,reason="Explicit aggregate member importance")


def node100(uid):return knowledge_score(uid,"confirmed-rubric-1",[rule("independent",1)],[observation(uid,"independent",4)])


def node85(uid):
    return knowledge_score(uid,"confirmed-rubric-2",[rule("understand",3),rule("apply",2)],
        [observation(uid,"understand",3),observation(uid,"apply",4)])


class MasteryTests(unittest.TestCase):
    def test_rule_must_be_confirmed_complete_and_zero_is_measured(self):
        no_rule=knowledge_score("k",None,[rule("a",1)],[observation("k","a",4)])
        self.assertIsNone(no_rule["value"]);self.assertEqual(no_rule["reason"],"unconfirmed-rule")
        empty=knowledge_score("k","r",[],[]);self.assertIsNone(empty["value"])
        incomplete=knowledge_score("k","r",[rule("a",1),rule("b",1)],[observation("k","a",4)])
        self.assertIsNone(incomplete["value"]);self.assertEqual(incomplete["missingCriterionIds"],["b"])
        self.assertEqual(incomplete["items"][0]["state"],"verified")
        actual_zero=knowledge_score("k","r",[rule("a",1)],[observation("k","a",0)])
        self.assertEqual(actual_zero["value"],0);self.assertEqual(actual_zero["exact"],dict(numerator=0,denominator=1))
        self.assertFalse(actual_zero["items"][0]["passed"]);self.assertEqual(actual_zero["state"],"verified")

    def test_explicit_85_node_and_90_vs_92_5_verified_only(self):
        ids=[f"known{i}" for i in range(10)]
        records=[node100(uid) if i<5 else node85(uid) for i,uid in enumerate(ids)]
        weights=[importance(uid,1 if i<5 else 2) for i,uid in enumerate(ids)]
        self.assertEqual(records[-1]["value"],85)
        self.assertEqual(records[-1]["exact"],dict(numerator=85,denominator=1))
        baseline=aggregate(ids,records,"confirmed-weight-v1",weights)
        self.assertEqual(baseline["mastery"],90);self.assertEqual(baseline["ordinary"],92.5)
        self.assertEqual(baseline["ordinaryExact"],dict(numerator=185,denominator=2))
        expanded=aggregate(ids+[f"pending{i}" for i in range(90)],records,"confirmed-weight-v1",weights)
        self.assertEqual(expanded["mastery"],90);self.assertEqual(expanded["masteryExact"],dict(numerator=90,denominator=1))
        self.assertEqual((expanded["verifiedCount"],expanded["pendingCount"],expanded["totalCount"]),(10,90,100))
        self.assertEqual(expanded["coveragePercent"],10)
        self.assertEqual(baseline["weightDigest"],expanded["weightDigest"])
        # Duplicated projections do not create another canonical member/score.
        duplicate=aggregate(ids+ids,records+records,"confirmed-weight-v1",weights+weights)
        self.assertEqual((duplicate["totalCount"],duplicate["mastery"],duplicate["ordinary"]),(10,90,92.5))

    def test_exact_rational_and_approved_weight_versions(self):
        record=knowledge_score("a","r",[rule("m","2.5"),rule("n","1.25")],[observation("a","m",4),observation("a","n",3)])
        self.assertEqual(record["exact"],dict(numerator=275,denominator=3))
        # (91⅔*2 + 100*1)/3 = 850/9, without intermediate rounding.
        weighted=aggregate(["a","b"],[record,node100("b")],"w1",[importance("a",2),importance("b",1)])
        self.assertEqual(weighted["masteryExact"],dict(numerator=850,denominator=9))
        self.assertEqual(weighted["ordinaryExact"],dict(numerator=575,denominator=6))
        changed=knowledge_score("a","r2",[rule("m",2),rule("n",1)],[observation("a","m",4),observation("a","n",3)])
        self.assertEqual(record["exact"],changed["exact"]);self.assertNotEqual(record["ruleDigest"],changed["ruleDigest"])

    def test_missing_and_conflicting_weights_never_invent_value(self):
        records=[node100("a"),node85("b")]
        no_version=aggregate(["a","b"],records,None,[importance("a",1),importance("b",2)])
        self.assertIsNone(no_version["mastery"]);self.assertEqual(no_version["verifiedCount"],2);self.assertEqual(no_version["ordinary"],92.5)
        missing=aggregate(["a","b"],records,"w",[importance("a",1)])
        self.assertIsNone(missing["mastery"]);self.assertEqual(missing["missingWeightIds"],["b"])
        conflicting=aggregate(["a","b"],records,"w",[importance("a",1),importance("b",2),importance("b",3)])
        self.assertIsNone(conflicting["mastery"]);self.assertEqual(conflicting["conflictingWeightIds"],["b"])
        for value in (0,-1,True,"NaN","1e20",1_000_001,"0.00000001"):
            with self.assertRaises(ValueError):knowledge_score("a","r",[rule("c",value)],[observation("a","c",4)])
        with self.assertRaises(ValueError):knowledge_score("a","r",[rule("c",1),rule("c",1)],[])

    def test_repeat_receipt_and_conflicting_current_sources_cannot_inflate(self):
        a=observation("k","a",4);different=observation("k","a",3,receiptId="other",evidenceFingerprint=proof("other"))
        repeat=knowledge_score("k","r",[rule("a",1)],[a,a.copy()]);self.assertEqual(repeat["value"],100)
        self.assertEqual(repeat["evidenceReceiptIds"],[a["receiptId"]])
        self.assertIsNone(knowledge_score("k","r",[rule("a",1)],[a,different])["value"])
        self.assertIsNone(knowledge_score("k","r",[rule("a",1)],[a,dict(a,state="withdrawn")])["value"])
        ambiguous_same=knowledge_score("k","r",[rule("a",1),rule("b",1)],[a,dict(a,criterionId="b")])
        self.assertIsNone(ambiguous_same["value"]);self.assertEqual(set(ambiguous_same["missingCriterionIds"]),{"a","b"})
        untrusted=knowledge_score("k","r",[rule("a",1)],[dict(a,evidenceFingerprint="not-a-real-fingerprint")]);self.assertIsNone(untrusted["value"])
        # Repackaging one actual criterion receipt as two different knowledge
        # nodes is not two current formal canonical results.
        other=knowledge_score("other","r",[rule("a",1)],[a.copy()])
        dup=aggregate(["k","other"],[repeat,other],"w",[importance("k",1),importance("other",1)])
        self.assertEqual(dup["verifiedCount"],0);self.assertIsNone(dup["mastery"]);self.assertEqual(dup["duplicateReceiptIds"],[a["receiptId"]])

    def test_empty_aggregates_and_stage_scope_is_only_confirmed_members(self):
        empty=aggregate([],[],None,[]);self.assertIsNone(empty["mastery"]);self.assertIsNone(empty["coveragePercent"])
        pending=aggregate(["kw"],[],"w",[importance("kw",1)]);self.assertIsNone(pending["mastery"]);self.assertEqual(pending["coveragePercent"],0)
        original=[f"planned{i}" for i in range(100)];collected=original[:60];candidates=[f"candidate{i}" for i in range(50)]
        initial=exploration(original,collected+collected+["outside"])
        self.assertEqual((initial["percent"],initial["collectedCount"],initial["plannedCount"]),(60,60,100))
        # Neither candidate generation nor confirmation into ANOTHER stage
        # alters the current scope. Only confirmed append changes this set.
        self.assertEqual(exploration(original,collected),initial)
        new_stage=exploration(candidates,collected);self.assertEqual(new_stage["plannedCount"],50);self.assertEqual(new_stage["collectedCount"],0)
        self.assertEqual(exploration(original,collected)["percent"],60)
        expanded=exploration(original+candidates+candidates,collected)
        self.assertEqual((expanded["percent"],expanded["collectedCount"],expanded["plannedCount"]),(40,60,150))
        self.assertIsNone(exploration([],collected)["percent"])


if __name__=="__main__":unittest.main(verbosity=2)

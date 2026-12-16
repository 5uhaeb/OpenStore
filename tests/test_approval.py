import unittest
from repo2app.approval import evaluate, REQUIRED

class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.r={"sha256":"a"*64,"kind":"apk"}
        self.e={k:{"sha256":"a"*64,"passed":True,"reference":"trusted-test-fixture"} for k in (*REQUIRED,"signature_verified","release_signing","permissions_review")}
    def test_fail_closed(self):
        self.assertFalse(evaluate(self.r,{})["eligible"])
    def test_bound_evidence(self):
        self.e["signature_verified"]["sha256"]="b"*64
        self.assertIn("signature_verified",evaluate(self.r,self.e)["missing"])
    def test_all_gates(self):
        self.assertTrue(evaluate(self.r,self.e)["eligible"])
    def test_debug_not_approved(self):
        self.e["release_signing"]["passed"]=False
        self.assertFalse(evaluate(self.r,self.e)["eligible"])

import unittest
from evaluations.grader import grade
from evaluations.metrics import summarize

class EvaluationTests(unittest.TestCase):
    def test_pending_not_success(self):
        annotation={"expected_findings":[{"control_id":"AC-1","expected_status":"partial","exception_detected":True,"severity":"critical","description":"MFA exception"}]}
        result=grade({"controls":[{"id":"AC-1","status":"partial"}]},annotation)
        metrics=summarize([{"grade":result}])
        self.assertEqual(metrics["control_status_accuracy"],1)
        self.assertIsNone(metrics["critical_recall"])
        self.assertEqual(metrics["pending_adjudication"],1)
        result["findings"][0]["exception_detected"]=False
        self.assertEqual(summarize([{"grade":result}])["critical_recall"],0)
    def test_stub_rejected(self):
        with self.assertRaises(ValueError):
            grade({"_stub":True},{})
    def test_execution_failure(self):
        self.assertEqual(summarize([{"error_type":"Timeout"}])["execution_failures"],1)

if __name__=="__main__":
    unittest.main()

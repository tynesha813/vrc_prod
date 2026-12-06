import unittest
from core.finding_severity import RiskInput, assess_risk

class RiskPolicyTests(unittest.TestCase):
    def evaluate(self, **kwargs):
        base = dict(supplier_criticality="low", data_sensitivity="low",
                    control_design="adequate", operating_effectiveness="effective",
                    evidence_sufficiency="sufficient", finding_present=False)
        base.update(kwargs)
        return assess_risk(RiskInput(**base))

    def test_clean_control_has_residual_risk_not_finding(self):
        r=self.evaluate()
        self.assertEqual(r["coverage"],"covered")
        self.assertEqual(r["residual_risk"],"low")
        self.assertIsNone(r["finding_severity"])
        self.assertFalse(r["human_escalation_required"])

    def test_high_finding(self):
        r=self.evaluate(data_sensitivity="high",finding_present=True,operating_effectiveness="ineffective")
        self.assertEqual(r["finding_severity"],"high")
        self.assertIn("R02",r["rule_ids"])

    def test_critical_overrides(self):
        for flag,rule in [("unauthorized_ai_training","R03"),("cross_tenant_exposure","R04")]:
            with self.subTest(flag=flag):
                r=self.evaluate(**{flag:True})
                self.assertEqual(r["finding_severity"],"critical")
                self.assertIn(rule,r["rule_ids"])
                self.assertIn("R01",r["rule_ids"])

    def test_privileged_mfa(self):
        r=self.evaluate(privileged_production_mfa_gap=True,data_sensitivity="high")
        self.assertEqual(r["finding_severity"],"critical")
        self.assertIn("R05",r["rule_ids"])

    def test_external_vulnerability(self):
        for severity in ("high","critical"):
            r=self.evaluate(external_vulnerability_severity=severity)
            self.assertEqual(r["finding_severity"],severity)
            self.assertIn("R06",r["rule_ids"])

    def test_critical_supplier_recovery(self):
        r=self.evaluate(supplier_criticality="high",missing_response_or_recovery=True)
        self.assertIn("R07",r["rule_ids"])
        self.assertTrue(r["human_escalation_required"])

    def test_security_quarantine(self):
        for flag in ("suspected_prompt_injection","suspected_unauthorized_disclosure"):
            r=self.evaluate(**{flag:True})
            self.assertTrue(r["quarantine"])
            self.assertIn("R08",r["rule_ids"])

    def test_privacy_routing(self):
        r=self.evaluate(retention_deletion_gap=True,personal_data=True)
        self.assertIn("Privacy",r["routes"])
        self.assertIn("R09",r["rule_ids"])
        self.assertTrue(r["human_escalation_required"])

    def test_unknown_personal_data(self):
        r=self.evaluate(retention_deletion_gap=True)
        self.assertIn("R10",r["rule_ids"])

    def test_missing_evidence_is_not_confirmed_failure(self):
        r=self.evaluate(evidence_sufficiency="insufficient",finding_present=None)
        self.assertEqual(r["coverage"],"unknown")
        self.assertIsNone(r["finding_severity"])
        self.assertTrue(r["human_escalation_required"])

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            self.evaluate(supplier_criticality="invalid")
        with self.assertRaises(ValueError):
            self.evaluate(cross_tenant_exposure="false")

    def test_determinism(self):
        self.assertEqual(self.evaluate(),self.evaluate())

if __name__=="__main__":
    unittest.main()

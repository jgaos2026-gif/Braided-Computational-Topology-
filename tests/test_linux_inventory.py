import unittest
from bct_computer.linux_inventory import Inventory, assess_profile
class TestLinuxInventory(unittest.TestCase):
    def test_profile_assessment_is_review_only(self):
        i=Inventory(("openssh","extra"),("sshd","unused"),"dpkg")
        r=assess_profile(i,{"required_packages":["openssh"],"allowed_packages":["openssh"],
                            "required_services":["sshd"],"allowed_services":["sshd"]})
        self.assertEqual(r["score_type"],"profile_alignment_not_security_score")
        self.assertEqual(r["unexpected_packages"],["extra"]); self.assertEqual(r["unexpected_services"],["unused"])
        self.assertFalse(r["automatic_changes_made"]); self.assertEqual(len(r["recommendations"]),2)
    def test_missing_required_items_are_penalized(self):
        r=assess_profile(Inventory((),(),"rpm"),{"required_packages":["mission-agent"],"allowed_packages":["mission-agent"]})
        self.assertEqual(r["missing_required_packages"],["mission-agent"]); self.assertLess(r["score"],100)
if __name__=="__main__": unittest.main()

import unittest
from bct_computer.rooms_api import run_fault_injection

class RoomsAPITests(unittest.TestCase):
    def test_isolated_fault_injection_proves_fail_closed_memory_admission(self):
        result=run_fault_injection()
        self.assertTrue(result["passed"],result)
        self.assertEqual(result["observed"]["hot_items"],0)
        self.assertEqual(result["observed"]["quarantined_pockets"],1)
        self.assertTrue(any(g["gate"]=="verify" and not g["passed"] for g in result["observed"]["gates"]))

if __name__=="__main__": unittest.main()

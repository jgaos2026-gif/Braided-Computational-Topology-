import unittest
from bct_computer.linux_hardening import build_review_plan,compare_policy,evaluate_policy
class LinuxHardeningTests(unittest.TestCase):
 def setUp(self):
  self.inventory={"package_manager":"dpkg","packages":[{"name":"openssh-server"},{"name":"mission-agent"}],
   "services":[{"unit":"ssh.service","enabled":True},{"unit":"mission-agent.service","enabled":True}],
   "listening_sockets":[{"local_address":"0.0.0.0:22"}]}
  self.policy={"policy_id":"DON27BZ02-NV010-lab-v1","required_packages":["mission-agent"],
   "required_services":["mission-agent.service"],"prohibited_enabled_services":["telnet.service"],
   "allowed_listening_ports":[22],"review_packages_for_removal":["openssh-server","mission-agent"],
   "review_services_for_disable":["ssh.service","mission-agent.service"]}
 def test_policy_score_explains_checks(self):
  r=evaluate_policy(self.inventory,self.policy); self.assertEqual(r["score"],100.0); self.assertEqual(r["total"],4)
  self.assertIn("not a certified security rating",r["score_label"])
 def test_review_plan_never_selects_required_components(self):
  p=build_review_plan(self.inventory,self.policy); self.assertEqual(p["packages_for_dependency_review"],["openssh-server"])
  self.assertEqual(p["services_for_disable_review"],["ssh.service"]); self.assertFalse(p["execution_performed"])
  self.assertIn("apt-get",p["package_manager_simulation_command"])
 def test_disallowed_port_lowers_score(self):
  after=dict(self.inventory); after["listening_sockets"]=[{"local_address":"0.0.0.0:23"}]
  r=compare_policy(self.inventory,after,self.policy); self.assertLess(r["after"]["score"],r["before"]["score"])
 def test_policy_must_be_versioned_and_measurable(self):
  with self.assertRaises(ValueError): evaluate_policy(self.inventory,{})
  with self.assertRaises(ValueError): evaluate_policy(self.inventory,{"policy_id":"empty"})
if __name__=="__main__": unittest.main()

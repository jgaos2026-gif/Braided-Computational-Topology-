#!/usr/bin/env python3
"""Unit tests for jga_harden.py. Pure-function tests only -- no host changes.

Run:  python3 -m unittest discover -s tests -v
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jga_harden import (BENCHMARK_MAP, SCORING_RULES, SYSCTL_EXPECTED,
                        _cron_command_target, _parse_cron_text, _parse_ss,
                        _parse_sshd_config_ordered, analyze, approve_plan,
                        build_plan, classify_packages, classify_services,
                        score_baseline)


def good_sysctl() -> dict:
    return {k: v for k, (v, _w) in SYSCTL_EXPECTED.items()}


def make_baseline(**overrides) -> dict:
    b = {
        "services": {
            "unit_files": {
                "systemd-journald": "enabled",
                "rsyslog": "enabled",
                "nginx": "disabled",
            },
            "running": ["systemd-journald"],
            "required_by": {},
        },
        "ports": [],
        "ports_tool": "ss",
        "packages": ["systemd", "coreutils", "python3"],
        "sysctl": good_sysctl(),
        "login_defs": {"PASS_MAX_DAYS": "90", "PASS_MIN_DAYS": "1",
                       "PASS_WARN_AGE": "7", "UMASK": "022"},
        "sshd": {"installed": False, "PermitRootLogin": None,
                 "PasswordAuthentication": None, "PermitEmptyPasswords": None,
                 "Ciphers": None, "MACs": None, "KexAlgorithms": None,
                 "Port": None, "Protocol": None, "config_present": False,
                 "config_files": [], "host_keys": []},
        "sensitive_files": [
            {"path": "/etc/passwd", "present": True, "mode": 0o644,
             "mode_str": "644", "uid": 0, "gid": 0, "expected_mode": "644",
             "accepted_modes": ["644"], "purpose": "user account database",
             "ok": True},
            {"path": "/etc/shadow", "present": True, "mode": 0o640,
             "mode_str": "640", "uid": 0, "gid": 0, "expected_mode": "640",
             "accepted_modes": ["600", "640"], "purpose": "password hashes",
             "ok": True},
        ],
        "cron": {"cron_daemon_installed": True,
                 "at_daemon_installed": False, "files": [],
                 "root_entries": [], "user_crontabs": [], "periodic": {},
                 "at_jobs": []},
        "world_writable_system_files": [],
        "suid_binaries": ["/usr/bin/sudo", "/usr/bin/passwd", "/usr/bin/su"],
        "firewall": {"inspected": False, "tool": None, "rules": None,
                     "reason": "cannot inspect (test)"},
    }
    b.update(overrides)
    return b


def make_profile() -> dict:
    return {
        "name": "test-profile",
        "required_services": ["systemd-journald"],
        "allowed_services": ["rsyslog"],
        "required_packages": [],
        "allowed_packages": [],
        "required_ports": [],
    }


class TestScoreCleanHost(unittest.TestCase):
    def test_clean_host_scores_100(self):
        r = score_baseline(make_baseline(), make_profile())
        self.assertEqual(r["score"], 100)
        self.assertEqual(r["findings"], [])
        # Firewall unknown is a gap, not a deduction and not a pass.
        self.assertTrue(any("firewall" in g for g in r["gaps"]))


class TestScoreFindings(unittest.TestCase):
    def test_nginx_enabled_and_installed(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "enabled"
        b["packages"] = ["systemd", "coreutils", "python3", "nginx"]
        r = score_baseline(b, make_profile())
        # -6 (enabled unnecessary service) -2 (unnecessary package) = 92
        self.assertEqual(r["score"], 92)
        codes = {f["code"] for f in r["findings"]}
        self.assertIn("service_enabled_unnecessary", codes)
        self.assertIn("package_unnecessary", codes)

    def test_exposed_port(self):
        b = make_baseline()
        b["ports"] = [{"protocol": "tcp", "address": "0.0.0.0", "port": 8080,
                       "loopback": False}]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 95)

    def test_loopback_port_not_scored(self):
        b = make_baseline()
        b["ports"] = [{"protocol": "tcp", "address": "127.0.0.1",
                       "port": 8080, "loopback": True}]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 100)

    def test_insecure_sysctl(self):
        b = make_baseline()
        b["sysctl"]["net.ipv4.conf.all.accept_redirects"] = "1"
        b["sysctl"]["net.ipv4.conf.all.send_redirects"] = "1"
        b["sysctl"]["net.ipv4.conf.all.log_martians"] = "0"
        r = score_baseline(b, make_profile())
        # -4 -4 -2 = 90
        self.assertEqual(r["score"], 90)

    def test_weak_password_policy(self):
        b = make_baseline()
        b["login_defs"] = {"PASS_MAX_DAYS": "99999", "PASS_MIN_DAYS": "0",
                           "PASS_WARN_AGE": "7", "UMASK": "022"}
        r = score_baseline(b, make_profile())
        # -5 -1 = 94
        self.assertEqual(r["score"], 94)

    def test_unexpected_suid_and_world_writable(self):
        b = make_baseline()
        b["suid_binaries"] = ["/usr/bin/sudo", "/usr/bin/evil-suid"]
        b["world_writable_system_files"] = ["/etc/evil.conf"]
        r = score_baseline(b, make_profile())
        # -3 -2 = 95
        self.assertEqual(r["score"], 95)

    def test_score_is_deterministic(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "enabled"
        r1 = score_baseline(b, make_profile())
        r2 = score_baseline(b, make_profile())
        self.assertEqual(r1["score"], r2["score"])
        self.assertEqual(r1["findings"], r2["findings"])

    def test_score_floor_zero(self):
        b = make_baseline()
        b["ports"] = [{"protocol": "tcp", "address": "0.0.0.0",
                       "port": p, "loopback": False}
                      for p in range(8000, 8010)]
        r = score_baseline(b, make_profile())
        self.assertGreaterEqual(r["score"], 0)


class TestClassify(unittest.TestCase):
    def test_nginx_unnecessary(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "enabled"
        svc = classify_services(b, make_profile())
        self.assertEqual(svc["nginx"]["classification"], "UNNECESSARY")
        self.assertIn("not in mission profile",
                      "; ".join(svc["nginx"]["reasons"]))

    def test_required_service_retained(self):
        svc = classify_services(make_baseline(), make_profile())
        self.assertEqual(svc["systemd-journald"]["classification"],
                         "REQUIRED")

    def test_base_service_retained(self):
        b = make_baseline()
        b["services"]["unit_files"]["dmesg"] = "enabled"
        svc = classify_services(b, make_profile())
        self.assertEqual(svc["dmesg"]["classification"], "RETAIN")

    def test_dependency_retained(self):
        b = make_baseline()
        b["services"]["unit_files"]["my-helper"] = "disabled"
        b["services"]["required_by"] = {"systemd-journald": ["my-helper"]}
        svc = classify_services(b, make_profile())
        self.assertEqual(svc["my-helper"]["classification"], "RETAIN")

    def test_hostname_service_not_flagged_as_dns(self):
        # Regression: 'named' must not match inside 'hostnamed'.
        b = make_baseline()
        b["services"]["unit_files"]["systemd-hostnamed"] = "static"
        svc = classify_services(b, make_profile())
        self.assertEqual(svc["systemd-hostnamed"]["classification"],
                         "RETAIN")

    def test_unknown_service_is_review_not_unnecessary(self):
        b = make_baseline()
        b["services"]["unit_files"]["some-obscure-thing"] = "enabled"
        svc = classify_services(b, make_profile())
        self.assertEqual(svc["some-obscure-thing"]["classification"],
                         "REVIEW")

    def test_package_classification(self):
        b = make_baseline()
        b["packages"] = ["systemd", "nginx", "coreutils"]
        pkgs = classify_packages(b, make_profile())
        self.assertEqual(pkgs["nginx"]["classification"], "UNNECESSARY")
        self.assertNotIn("systemd", pkgs)  # not judged


class TestPlan(unittest.TestCase):
    def _plan_for(self, baseline):
        profile = make_profile()
        return build_plan(baseline, analyze(baseline, profile), profile)

    def test_plan_has_disable_for_enabled_nginx(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "enabled"
        b["packages"] = ["systemd", "nginx"]
        plan = self._plan_for(b)
        types = [(a["type"], a["scope"]) for a in plan["actions"]]
        self.assertIn(("disable-service", "this-system"), types)
        self.assertIn(("remove-package", "target-system"), types)

    def test_plan_has_login_policy_for_weak_policy(self):
        b = make_baseline()
        b["login_defs"] = {"PASS_MAX_DAYS": "99999", "PASS_MIN_DAYS": "0",
                           "PASS_WARN_AGE": "7", "UMASK": "022"}
        plan = self._plan_for(b)
        kinds = [a["type"] for a in plan["actions"]]
        self.assertIn("set-login-policy", kinds)

    def test_plan_has_sysctl_conf_for_insecure_sysctl(self):
        b = make_baseline()
        b["sysctl"]["net.ipv4.conf.all.accept_redirects"] = "1"
        plan = self._plan_for(b)
        kinds = [(a["type"], a["scope"]) for a in plan["actions"]]
        self.assertIn(("write-sysctl-conf", "this-system"), kinds)
        self.assertIn(("apply-sysctl-runtime", "target-system"), kinds)

    def test_clean_host_plan_has_no_actions(self):
        plan = self._plan_for(make_baseline())
        self.assertEqual(plan["actions"], [])

    def test_approve_only_safe_actions(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "enabled"
        b["packages"] = ["systemd", "nginx"]
        plan = self._plan_for(b)
        plan = approve_plan(plan, "tester", None, approve_all_safe=True)
        approved = [a for a in plan["actions"] if a["approved"]]
        self.assertTrue(approved)
        for a in approved:
            self.assertEqual(a["scope"], "this-system")
        # The package removal must NOT be approved.
        removed = [a for a in plan["actions"]
                   if a["type"] == "remove-package"]
        self.assertTrue(removed)
        self.assertFalse(removed[0]["approved"])

    def test_approve_refuses_target_system_action(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "enabled"
        b["packages"] = ["systemd", "nginx"]
        plan = self._plan_for(b)
        target = [a["id"] for a in plan["actions"]
                  if a["type"] == "remove-package"][0]
        with self.assertRaises(ValueError):
            approve_plan(plan, "tester", [target])

    def test_approve_refuses_unknown_id(self):
        plan = self._plan_for(make_baseline())
        with self.assertRaises(ValueError):
            approve_plan(plan, "tester", ["A99"])

    def test_apply_refuses_without_approval(self):
        from jga_harden import apply_plan
        import tempfile
        plan = self._plan_for(make_baseline())
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "plan.json"
            p.write_text(json.dumps(plan))
            with self.assertRaises(SystemExit) as cm:
                apply_plan(p, Path(d))
            self.assertEqual(cm.exception.code,
                             "REFUSED: no operator approval recorded on "
                             "this plan. Run 'approve' first. Nothing was "
                             "changed.")


class TestRealProfile(unittest.TestCase):
    def test_profile_file_loads(self):
        p = Path(__file__).resolve().parent.parent / "mission_profile.json"
        prof = json.loads(p.read_text())
        self.assertEqual(prof["name"], "jga-demo-edge-node-ubuntu-24.04")
        self.assertIn("systemd-journald", prof["required_services"])
        self.assertEqual(prof["required_ports"], [])


class TestPortParsing(unittest.TestCase):
    def test_ss_process_extracted(self):
        out = ("State Recv-Q Send-Q Local Address:Port Peer Address:Port "
               "Process\n"
               "LISTEN 0 4096 0.0.0.0:80 0.0.0.0:* "
               'users:(("nginx",pid=1234,fd=6))\n'
               "LISTEN 0 4096 127.0.0.1:5432 0.0.0.0:* "
               'users:(("postgres",pid=99,fd=7))')
        ports = _parse_ss(out)
        self.assertEqual(len(ports), 2)
        self.assertEqual(ports[0]["process"], "nginx")
        self.assertEqual(ports[0]["port"], 80)
        self.assertFalse(ports[0]["loopback"])
        self.assertEqual(ports[1]["process"], "postgres")
        self.assertTrue(ports[1]["loopback"])

    def test_netstat_process_extracted(self):
        out = ("Proto Recv-Q Send-Q Local Address Foreign Address State "
               "PID/Program name\n"
               "tcp 0 0 0.0.0.0:22 0.0.0.0:* LISTEN 1234/sshd")
        ports = _parse_ss(out)
        self.assertEqual(len(ports), 1)
        self.assertEqual(ports[0]["process"], "sshd")
        self.assertEqual(ports[0]["port"], 22)

    def test_no_process_recorded_as_none(self):
        out = ("State Recv-Q Send-Q Local Address:Port Peer Address:Port "
               "Process\n"
               "LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:*")
        ports = _parse_ss(out)
        self.assertEqual(len(ports), 1)
        self.assertIsNone(ports[0]["process"])


class TestSshdConfigParsing(unittest.TestCase):
    def test_first_value_wins(self):
        eff: dict = {}
        _parse_sshd_config_ordered(
            "PermitRootLogin yes\nPasswordAuthentication no\n", eff, [], set())
        _parse_sshd_config_ordered(
            "PermitRootLogin no\n", eff, [], set())
        self.assertEqual(eff["PermitRootLogin"], "yes")
        self.assertEqual(eff["PasswordAuthentication"], "no")

    def test_comments_and_blanks_ignored(self):
        eff: dict = {}
        _parse_sshd_config_ordered(
            "# a comment\n\n  \nPort 22\n#Port 2222\n", eff, [], set())
        self.assertEqual(eff, {"Port": "22"})


class TestCronParsing(unittest.TestCase):
    def test_system_crontab_entry(self):
        text = ("# comment\n30 3 * * 0 root /usr/sbin/e2scrub_all -A -r\n"
                "PATH=/usr/bin:/bin\n")
        entries = _parse_cron_text(text, True, "/etc/cron.d/x")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["user"], "root")
        self.assertEqual(entries[0]["schedule"], "30 3 * * 0")
        self.assertEqual(entries[0]["command"],
                         "/usr/sbin/e2scrub_all -A -r")

    def test_user_crontab_entry(self):
        entries = _parse_cron_text("0 2 * * * /home/u/backup.sh\n",
                                   False, "root-crontab")
        self.assertEqual(len(entries), 1)
        self.assertIsNone(entries[0]["user"])
        self.assertEqual(entries[0]["command"], "/home/u/backup.sh")

    def test_command_target_strips_guard_and_env(self):
        self.assertEqual(
            _cron_command_target(
                "test -e /run/systemd/system || SERVICE_MODE=1 "
                "/usr/lib/e2scrub_all_cron"),
            "/usr/lib/e2scrub_all_cron")
        self.assertEqual(
            _cron_command_target("/sbin/e2scrub_all -A -r"),
            "/sbin/e2scrub_all")
        self.assertIsNone(_cron_command_target("echo hi | logger"))
        self.assertIsNone(_cron_command_target("backup.sh"))


class TestNewFindings(unittest.TestCase):
    def _bad_shadow(self):
        b = make_baseline()
        b["sensitive_files"] = [
            {"path": "/etc/shadow", "present": True, "mode": 0o644,
             "mode_str": "644", "uid": 0, "gid": 0, "expected_mode": "640",
             "accepted_modes": ["600", "640"], "purpose": "password hashes",
             "ok": False},
        ]
        return b

    def test_sensitive_file_perms_scored(self):
        r = score_baseline(self._bad_shadow(), make_profile())
        # -4 for /etc/shadow world-readable
        self.assertEqual(r["score"], 96)
        codes = {f["code"] for f in r["findings"]}
        self.assertIn("sensitive_file_perms", codes)

    def test_absent_sensitive_file_not_scored(self):
        b = make_baseline()
        b["sensitive_files"] = [
            {"path": "/etc/ssh/sshd_config", "present": False, "mode": None,
             "mode_str": None, "uid": None, "gid": None,
             "expected_mode": "600", "accepted_modes": ["600"],
             "purpose": "SSH daemon configuration", "ok": None},
        ]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 100)

    def test_root_cron_world_writable_target(self):
        b = make_baseline()
        b["cron"]["root_entries"] = [
            {"source": "/etc/cron.d/x", "schedule": "0 2 * * *",
             "user": "root", "command": "/opt/job.sh",
             "target": "/opt/job.sh", "target_exists": True,
             "target_mode": 0o777, "target_mode_str": "777",
             "target_world_writable": True, "file_world_writable": False},
        ]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 96)
        self.assertIn("root_cron_risk",
                      {f["code"] for f in r["findings"]})

    def test_root_cron_missing_target(self):
        b = make_baseline()
        b["cron"]["root_entries"] = [
            {"source": "/etc/cron.d/x", "schedule": "0 2 * * *",
             "user": "root", "command": "/opt/gone.sh",
             "target": "/opt/gone.sh", "target_exists": False,
             "target_mode": None, "target_mode_str": None,
             "target_world_writable": None, "file_world_writable": False},
        ]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 96)

    def test_root_cron_normal_entry_not_scored(self):
        b = make_baseline()
        b["cron"]["root_entries"] = [
            {"source": "/etc/cron.d/e2scrub_all", "schedule": "10 3 * * *",
             "user": "root", "command": "/sbin/e2scrub_all -A -r",
             "target": "/sbin/e2scrub_all", "target_exists": True,
             "target_mode": 0o755, "target_mode_str": "755",
             "target_world_writable": False, "file_world_writable": False},
        ]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 100)

    def test_world_writable_cron_file(self):
        b = make_baseline()
        b["cron"]["files"] = [
            {"path": "/etc/cron.d/x", "mode": 0o666, "mode_str": "666",
             "uid": 0, "world_writable": True},
        ]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 96)

    def test_unnecessary_service_listening(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "enabled"
        b["ports"] = [{"protocol": "tcp", "address": "0.0.0.0",
                       "port": 80, "loopback": False, "process": "nginx"}]
        r = score_baseline(b, make_profile())
        # -5 exposed port, -6 enabled unnecessary service,
        # -3 unnecessary service listening = 86
        self.assertEqual(r["score"], 86)
        codes = {f["code"] for f in r["findings"]}
        self.assertIn("unnecessary_service_listening", codes)
        self.assertIn("exposed_port", codes)
        ps = r["port_services"]
        self.assertEqual(len(ps), 1)
        self.assertEqual(ps[0]["service"], "nginx")
        self.assertEqual(ps[0]["service_classification"], "UNNECESSARY")

    def test_loopback_unnecessary_service_listening(self):
        b = make_baseline()
        b["services"]["unit_files"]["nginx"] = "disabled"
        b["ports"] = [{"protocol": "tcp", "address": "127.0.0.1",
                       "port": 8080, "loopback": True, "process": "nginx"}]
        r = score_baseline(b, make_profile())
        # loopback is not an exposed port, but the service is unnecessary
        # and listening: -3
        self.assertEqual(r["score"], 97)
        self.assertIn("unnecessary_service_listening",
                      {f["code"] for f in r["findings"]})

    def test_required_service_port_not_flagged(self):
        b = make_baseline()
        b["ports"] = [{"protocol": "tcp", "address": "127.0.0.1",
                       "port": 9999, "loopback": True,
                       "process": "systemd-journald"}]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 100)
        self.assertEqual(r["port_services"][0]["service_classification"],
                         "REQUIRED")

    def test_unknown_process_port_recorded_not_guessed(self):
        b = make_baseline()
        b["ports"] = [{"protocol": "tcp", "address": "0.0.0.0",
                       "port": 1234, "loopback": False, "process": None}]
        r = score_baseline(b, make_profile())
        self.assertEqual(r["port_services"][0]["service"], None)
        self.assertTrue(any("attack-surface probe" in g for g in r["gaps"]))

    def test_sshd_service_classified_unnecessary(self):
        b = make_baseline()
        b["services"]["unit_files"]["sshd"] = "enabled"
        svc = classify_services(b, make_profile())
        self.assertEqual(svc["sshd"]["classification"], "UNNECESSARY")

    def test_sshd_permit_empty(self):
        b = make_baseline()
        b["sshd"]["installed"] = True
        # Isolate the one finding: the other SSH settings are secure.
        b["sshd"]["PermitRootLogin"] = "no"
        b["sshd"]["PasswordAuthentication"] = "no"
        b["sshd"]["PermitEmptyPasswords"] = "yes"
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 95)
        self.assertIn("sshd_permit_empty",
                      {f["code"] for f in r["findings"]})

    def test_sshd_weak_cipher(self):
        b = make_baseline()
        b["sshd"]["installed"] = True
        b["sshd"]["PermitRootLogin"] = "no"
        b["sshd"]["PasswordAuthentication"] = "no"
        b["sshd"]["PermitEmptyPasswords"] = "no"
        b["sshd"]["Ciphers"] = "aes256-ctr,3des-cbc,aes128-ctr"
        b["sshd"]["MACs"] = "hmac-sha2-512"
        b["sshd"]["KexAlgorithms"] = "curve25519-sha256"
        r = score_baseline(b, make_profile())
        # -3 for the one weak cipher (3des-cbc)
        self.assertEqual(r["score"], 97)
        self.assertIn("sshd_weak_crypto",
                      {f["code"] for f in r["findings"]})

    def test_sshd_strong_crypto_not_scored(self):
        b = make_baseline()
        b["sshd"]["installed"] = True
        b["sshd"]["PermitRootLogin"] = "no"
        b["sshd"]["PasswordAuthentication"] = "no"
        b["sshd"]["PermitEmptyPasswords"] = "no"
        b["sshd"]["Ciphers"] = "aes256-ctr,aes128-ctr"
        b["sshd"]["MACs"] = "hmac-sha2-512"
        b["sshd"]["KexAlgorithms"] = "curve25519-sha256"
        r = score_baseline(b, make_profile())
        self.assertEqual(r["score"], 100)


class TestBenchmarkMap(unittest.TestCase):
    def test_every_scoring_code_is_mapped(self):
        for code in SCORING_RULES:
            self.assertIn(code, BENCHMARK_MAP,
                          f"{code} has no benchmark mapping entry")
            entry = BENCHMARK_MAP[code]
            self.assertIn("cis", entry)
            self.assertIn("stig", entry)
            self.assertTrue(entry["cis"] or entry["stig"] or entry["note"])

    def test_sysctl_codes_mapped_per_key(self):
        # Every sysctl key the tool checks has a CIS mapping entry in the
        # sysctl_insecure mapping (or an explicit "not verified" note).
        from jga_harden import SYSCTL_EXPECTED
        entry = BENCHMARK_MAP["sysctl_insecure"]
        text = " ".join(entry["cis"])
        for key in ("ip_forward", "send_redirects", "accept_redirects",
                    "rp_filter", "log_martians", "tcp_syncookies",
                    "randomize_va_space"):
            self.assertIn(key, text, f"{key} missing from CIS mapping")


if __name__ == "__main__":
    unittest.main()

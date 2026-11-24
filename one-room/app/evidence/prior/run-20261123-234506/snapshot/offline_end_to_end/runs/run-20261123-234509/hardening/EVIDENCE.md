# JGA Governed Linux Hardening -- Evidence Report

Tool: `jga_harden` 1.1.0 (Python stdlib only)
Generated: 2026-11-23T23:45:12Z (UTC)
Run directory: `/home/hatch/workspace/navy-combined-runner/runs/run-20261123-234506/snapshot/offline_end_to_end/runs/run-20261123-234509/hardening`
Profile: jga-demo-edge-node-ubuntu-24.04

## 1. Host baseline (before)
- OS: Ubuntu 24.04.5 LTS (kernel 7.0.0-44-generic)
- Package manager: dpkg -- 800 packages installed
- Services: 154 unit files, 1 running: systemd-journald
- Listening ports: 0 (none exposed)
- Users with a login shell: root, sync
- World-writable system files: 0
- SUID/SGID binaries: 16 (all on the standard allowlist)
- Firewall: UNKNOWN -- cannot inspect firewall rules from this environment (iptables/nft report permission denied; likely no CAP_NET_ADMIN). State is UNKNOWN, not a pass.
- Attack-surface probe: 0 listening port(s); 0 non-loopback; 0 owned by an unnecessary service
- Sensitive files checked: 9 (0 with incorrect permissions)
- Root cron entries: 2 (cron daemon installed: False; at daemon: False; at jobs: 0)
- SSH server installed: False; config present: False; host keys: 0
- Baseline SHA-256: `d8d23b93422ae0c054e7fe6b06141a2b12bf169c79285e6486da8c58cdaa000b`

## 2. Hardening score

| Stage | Score |
| --- | --- |
| Before | **76** |
| After apply | **88** |
| After rollback | **76** |

Score change from applied actions: +12 points.

Scoring rule (start at 100, subtract; caps noted):
- `exposed_port`: -5, cap 25 -- per non-loopback listening port not in the mission profile
- `service_enabled_unnecessary`: -6, cap 18 -- per enabled service classified UNNECESSARY
- `service_running_unnecessary`: -8, cap 24 -- per running service classified UNNECESSARY
- `package_unnecessary`: -2, cap 10 -- per installed package on the unnecessary list
- `sysctl_insecure`: -per-key (see SYSCTL_EXPECTED) -- per kernel/network setting whose runtime value is insecure
- `sshd_permit_root`: -5 -- SSH server permits root login
- `sshd_password_auth`: -3 -- SSH server permits password authentication
- `sshd_permit_empty`: -5 -- SSH server permits empty passwords
- `sshd_weak_crypto`: -3 -- SSH server configured with a known-weak cipher, MAC, or key-exchange algorithm
- `sensitive_file_perms`: -4, cap 16 -- per sensitive file with incorrect permissions or non-root owner (passwd, shadow, gshadow, group, sshd_config, SSH host keys)
- `root_cron_risk`: -4, cap 12 -- per risky root cron/at entry (world-writable target, missing target) or world-writable cron file
- `unnecessary_service_listening`: -3, cap 15 -- per listening port owned by a service classified UNNECESSARY
- `pass_max_days`: -5 -- PASS_MAX_DAYS > 90 (passwords effectively never expire)
- `pass_min_days`: -1 -- PASS_MIN_DAYS < 1 (no minimum password age)
- `world_writable`: -2, cap 10 -- per world-writable file under /etc, /usr/bin, /usr/sbin
- `unexpected_suid`: -3, cap 15 -- per SUID/SGID binary not on the standard allowlist
- Sysctl weights: ip_forward 5, accept_redirects 4, send_redirects 4, rp_filter 3, tcp_syncookies 3, randomize_va_space 3, kptr_restrict 2, dmesg_restrict 2, log_martians 2.
- The score is computed from the baseline JSON only, so anyone with the baseline and the mission profile can reproduce it exactly.

Findings before:
- [service_enabled_unnecessary] -6 `nginx` -- application service not in mission profile; not required by any running service; not running; enabled (can start on boot)
- [package_unnecessary] -2 `nginx` -- on unnecessary-package list and not in mission profile
- [sysctl_insecure] -4 `net.ipv4.conf.all.accept_redirects` -- runtime value is 1, expected 0
- [sysctl_insecure] -4 `net.ipv4.conf.all.send_redirects` -- runtime value is 1, expected 0
- [sysctl_insecure] -2 `net.ipv4.conf.all.log_martians` -- runtime value is 0, expected 1
- [pass_max_days] -5 `PASS_MAX_DAYS` -- PASS_MAX_DAYS is 99999 (passwords effectively never expire)
- [pass_min_days] -1 `PASS_MIN_DAYS` -- PASS_MIN_DAYS is 0 (no minimum password age)

Findings after apply:
- [package_unnecessary] -2 `nginx` -- on unnecessary-package list and not in mission profile
- [sysctl_insecure] -4 `net.ipv4.conf.all.accept_redirects` -- runtime value is 1, expected 0
- [sysctl_insecure] -4 `net.ipv4.conf.all.send_redirects` -- runtime value is 1, expected 0
- [sysctl_insecure] -2 `net.ipv4.conf.all.log_martians` -- runtime value is 0, expected 1

## 3. Required-function analysis

- Unnecessary services: nginx
- Unnecessary packages: nginx
- Services needing operator judgement (REVIEW, enabled or running): none
  (118 REVIEW units total, mostly static/disabled; only enabled or running ones are listed here)
- Required services retained and running: systemd-journald
- Required services missing: none

## 4. Change plan -- applied vs proposed-only

Applied (approved, reversible, verified):
- **A01** `disable-service` nginx -- UNNECESSARY service is enabled and can start on boot; application service not in mission profile; not required by any running service; not running; enabled (can start on boot) (reversible via: systemctl enable nginx (re-enables it))
- **A02** `set-login-policy` PASS_MAX_DAYS=90 -- PASS_MAX_DAYS is 99999; passwords effectively never expire (reversible via: restore the recorded previous value in /etc/login.defs)
- **A03** `set-login-policy` PASS_MIN_DAYS=1 -- PASS_MIN_DAYS is 0; no minimum password age (reversible via: restore the recorded previous value in /etc/login.defs)
- **A04** `write-sysctl-conf` /etc/sysctl.d/99-jga-hardening.conf -- persistent sysctl config for the insecure runtime settings: net.ipv4.conf.all.accept_redirects, net.ipv4.conf.all.log_martians, net.ipv4.conf.all.send_redirects (reversible via: delete /etc/sysctl.d/99-jga-hardening.conf)

Proposed only (NOT applied on this host):
- **A05** `apply-sysctl-runtime` sysctl --system -- apply the persistent sysctl config to the running kernel (scope: target-system; risk: medium: changes kernel networking behaviour; must be done on a target system with sysctl write access, not here)
- **A06** `remove-package` nginx -- package nginx is UNNECESSARY and installed (scope: target-system; risk: medium: package removal needs a snapshot and a dependency check on the target system; forbidden on this shared VM)

Apply results:
- A01 `disable-service` nginx: applied=True, verified=True -- Synchronizing state of nginx.service with SysV service script with /usr/lib/systemd/systemd-sysv-install.
Executing: /usr/lib/systemd/systemd-sysv-install disable nginx
Removed "/etc/systemd/system/multi-user.target.wants/nginx.service".
- A02 `set-login-policy` PASS_MAX_DAYS=90: applied=True, verified=True
- A03 `set-login-policy` PASS_MIN_DAYS=1: applied=True, verified=True
- A04 `write-sysctl-conf` /etc/sysctl.d/99-jga-hardening.conf: applied=True, verified=True -- runtime sysctl application attempted; see runtime_application. In this container the writes are denied (no sysctl write access), so the runtime values are unchanged and the persistent config takes effect on a target system at boot.

## 5. Verification (regression) after apply

- Score: 76 -> 88 (+12)
- [PASS] required service running: systemd-journald -- running
- [PASS] systemd-journald running -- journald is the host logging service
- [PASS] host agent processes present -- hatch and hatch-execd processes observed
- [PASS] systemd still responds -- systemctl is-system-running exit 0
- [PASS] python3 still works -- python3 interpreter runs
- [PASS] no new listening ports -- no new ports
- [PASS] no required service stopped -- none stopped
- Regression overall: PASS

## 6. Recovery / rollback

- Restored 4 of 4 items.
- [MATCH] service nginx enabled state: before=enabled, after rollback=enabled
- [MATCH] login.defs PASS_MAX_DAYS: before=99999, after rollback=99999
- [MATCH] login.defs PASS_MIN_DAYS: before=0, after rollback=0
- [MATCH] sysctl conf /etc/sysctl.d/99-jga-hardening.conf: before=absent, after rollback=absent
- [MATCH] sysctl net.ipv4.ip_forward: before=0, after rollback=0
- [MATCH] sysctl net.ipv4.conf.all.accept_redirects: before=1, after rollback=1
- [MATCH] sysctl net.ipv4.conf.all.send_redirects: before=1, after rollback=1
- [MATCH] sysctl net.ipv4.conf.all.rp_filter: before=2, after rollback=2
- [MATCH] sysctl net.ipv4.tcp_syncookies: before=1, after rollback=1
- [MATCH] sysctl kernel.randomize_va_space: before=2, after rollback=2
- [MATCH] sysctl kernel.kptr_restrict: before=1, after rollback=1
- [MATCH] sysctl kernel.dmesg_restrict: before=1, after rollback=1
- [MATCH] sysctl net.ipv4.conf.all.log_martians: before=0, after rollback=0
- Rollback correctness: PASS -- state matches the pre-change checkpoint
- Score after rollback: 76 (before was 76; matches)

## 7. Resource use (cost of running the tool)

- not recorded (this report was built from an older run without resource measurement)

## 8. Benchmark mapping

CIS = CIS Ubuntu Linux 24.04 LTS Benchmark v1.0.0. (CIS v2.0.0 renumbers some controls; this table is anchored to v1.0.0.) STIG = DISA STIG, Canonical Ubuntu 24.04 LTS (V1R7 current at writing). A control is listed only when its number was verified against a public source; 'not verified' means the mapping was not established, not that the check is unimportant. This table maps checks to benchmark controls -- it is not a claim of STIG/CIS certification.

| JGA finding | CIS (v1.0.0) | DISA STIG (UBTU-24) | Note |
| --- | --- | --- | --- |
| `exposed_port` | 2.1.22 Ensure only approved services are listening on a network interface | -- | STIG control ID not verified -- not mapped. |
| `package_unnecessary` | 2.1.x per service; 2.2.4 Ensure telnet client is not installed | telnet: V-270647; rsh-server: V-270648 (STIG-IDs not verified) | STIG IDs for other packages not verified -- not mapped. |
| `pass_max_days` | 5.4.1.1 Ensure password expiration is configured | -- | STIG control ID not verified -- not mapped. |
| `pass_min_days` | 5.4.1 Configure shadow password suite parameters (specific sub-control for minimum password age not verified in v1.0.0) | -- | STIG control ID not verified -- not mapped. |
| `root_cron_risk` | 2.4.1.2 permissions on /etc/crontab; 2.4.1.7 permissions on /etc/cron.d; 2.4.1.8 crontab restricted to authorized users; 2.4.2.1 at restricted to authorized users | -- | STIG control IDs not verified -- not mapped. |
| `sensitive_file_perms` | /etc/passwd: 7.1.1; /etc/shadow: 7.1.5; /etc/gshadow: 7.1.7; /etc/group: 7.1.3 (by sequence in the v1.0.0 table); /etc/ssh/sshd_config: 5.1.1; SSH private host keys: 5.1.2; SSH public host keys: 5.1.3 | -- | STIG control IDs not verified -- not mapped. |
| `service_enabled_unnecessary` | 2.1.x per service (2.1.18 web server, 2.1.2 avahi, 2.1.14 samba, 2.1.6 ftp server, 2.1.4 DNS server, 2.1.3 dhcp server, 2.1.7 ldap server, 2.1.9 nfs, 2.1.12 rpcbind, 2.1.15 snmp, 2.1.16 tftp, 2.1.21 MTA local-only) | telnet: V-270647 (must not have the telnet package installed); rsh-server: V-270648 (STIG-IDs not verified) | STIG IDs for other services not verified -- not mapped. |
| `service_running_unnecessary` | 2.1.x per service (same as service_enabled_unnecessary) | telnet: V-270647; rsh-server: V-270648 (STIG-IDs not verified) | STIG IDs for other services not verified -- not mapped. |
| `sshd_password_auth` | No direct control in CIS Ubuntu 24.04 v1.0.0 (related: 5.1.4 Ensure sshd access is configured) | -- | JGA check. STIG control ID not verified -- not mapped. |
| `sshd_permit_empty` | 5.1.19 Ensure sshd PermitEmptyPasswords is disabled | V-270717 -- must not allow unattended or automatic login via SSH (STIG-ID not verified) |  |
| `sshd_permit_root` | 5.1.20 Ensure sshd PermitRootLogin is disabled | -- | STIG control ID not verified -- not mapped. |
| `sshd_weak_crypto` | 5.1.6 Ensure sshd Ciphers are configured; 5.1.12 Ensure sshd KexAlgorithms is configured; 5.1.15 Ensure sshd MACs are configured | UBTU-24-100820 (V-270667, SV-270667) -- SSH daemon must use FIPS-approved algorithms |  |
| `sysctl_insecure` | ip_forward: 3.3.1.1; send_redirects: 3.3.1.4; accept_redirects: 3.3.1.8; rp_filter: 3.3.1.12; log_martians: 3.3.1.16; tcp_syncookies: 3.3.1.18; randomize_va_space: 1.5.1<br>kptr_restrict, dmesg_restrict: no numbered control verified in CIS v1.0.0 (kernel hardening, related to section 1.5 Additional Process Hardening) | -- | STIG control IDs not verified -- not mapped. |
| `unexpected_suid` | 7.1.13 Ensure SUID and SGID files are reviewed | -- | STIG control ID not verified -- not mapped. |
| `unnecessary_service_listening` | 2.1.22 Ensure only approved services are listening on a network interface<br>2.1.x per service (e.g. 2.1.18 web server, 2.1.2 avahi, 2.1.14 samba, 2.1.6 ftp server, 2.1.4 DNS server) | -- | STIG control ID not verified -- not mapped. |
| `world_writable` | 7.1.11 Ensure world writable files and directories are secured | -- | STIG control ID not verified -- not mapped. |

## 9. Gaps and limitations (not hidden)

- firewall: cannot inspect firewall rules from this environment (iptables/nft report permission denied; likely no CAP_NET_ADMIN). State is UNKNOWN, not a pass.
- ssh: no SSH server installed on this host; SSH configuration checks do not apply (recorded, not a pass and not a failure)
- This tool is not a penetration test and does not prove the system is secure.
- The hardening score is a posture score from observable facts, not a STIG/CIS certification.
- Runtime sysctl values could not be changed on this host (container blocks sysctl writes); the persistent config was written instead and takes effect on a target system at boot.
- Package removal and firewall changes were not performed on this shared VM; they are proposed-only.
- Windows hosts are out of scope for this Linux tool.

## 10. Reproducibility

Commands (run from this directory):
```
python3 jga_harden.py demo
```
Artifacts in this run directory:
- `analysis_before.json` (sha256 `618344d85e36145732caa3456920b608b438900c026de64af7b675f31e646b33`)
- `apply.json` (sha256 `f79761223c122100a4eb9dee34768259a4a99b90be415eba39a115dba884bb0f`)
- `baseline_before.json` (sha256 `9ce61e9efa962724b07fe5e4c62701f915df7690519f47ddf22b98df1317bae3`)
- `checkpoint.json` (sha256 `6e8db1be7490effd9426ce92ba3fcebc2ee5f2b5b6404e3f872d374ae6bd1747`)
- `login.defs.backup` (sha256 `26091fa084e8b4184c22cd877baae611427832fa5c03b668649c3bb168d8f1e2`)
- `plan.json` (sha256 `3448f0a00e1bd5fb686e6726bd6be3a3b4f890c5bf98de439ac3c91adffd75c9`)
- `rollback.json` (sha256 `369c49476c3283c19d59beb0e37e8cc773f858659e1cae554972e2b184fa201a`)
- `verification_after.json` (sha256 `93b6d87c6275b6557ade762283e4e380bfa5feb67f850d044e73ec08a820724b`)
- `verification_rollback.json` (sha256 `99f6971e26d940ff72a97c27950485515298550a44fc97495814ba5ea948ea49`)
- `EVIDENCE.md` (this report)
- `evidence.json` (machine-readable evidence, written alongside this report)

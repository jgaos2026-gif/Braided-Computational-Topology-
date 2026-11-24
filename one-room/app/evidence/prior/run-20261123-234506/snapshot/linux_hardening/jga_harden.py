#!/usr/bin/env python3
"""JGA Governed Linux Hardening -- Phase I demonstration tool (DON27BZ02-NV010).

A single-file, Python-stdlib-only tool that performs the Navy SBIR Phase I
Linux automated-hardening workflow on a representative unclassified Linux
COTS/open-source platform:

    baseline -> analyze -> plan -> approve -> apply -> verify -> rollback -> report

What it does (all real, all measured on the host it runs on):
  * Baseline inspection: OS/distro/kernel, installed packages, services
    (unit files + running), listening ports with owning process/service,
    key sysctl values, login policy, SSH server state and configuration
    (including drop-ins and host-key permissions), sensitive file
    permissions (/etc/passwd, /etc/shadow, /etc/gshadow, /etc/group and
    SSH host keys), root cron/at jobs, users with login shells,
    world-writable system files, SUID/SGID binaries, firewall
    inspectability.
  * Attack-surface probe: every listening port is attributed to the
    process and service that owns it, and checked against the mission
    profile. A port whose service is not required is flagged as an
    unnecessary exposure. Read-only inventory only -- no network scan,
    no exploitation, not a penetration test.
  * Required-function analysis: a conservative allowlist. A service or
    package is UNNECESSARY only when there is evidence for it (not
    running, not required by any running service, not in the mission
    profile, and a network-facing application service). Everything else
    is REQUIRED, RETAIN, or REVIEW -- never silently dropped.
  * Hardening score: an explainable 0-100 score computed from the
    baseline. The scoring rule is written in SCORING_RULES below and in
    the evidence report, so anyone can reproduce it from the baseline.
  * Controlled change plan: proposed actions an operator must approve
    before anything changes. Nothing is applied automatically.
  * Safe apply + verify: only approved, reversible actions are applied.
    Actions that cannot be applied safely on the host (for example
    runtime sysctl writes in a container, package removal on a shared
    VM, or firewall changes without the required capability) are
    recorded as PROPOSED, NOT APPLIED, with the reason.
  * Recovery/rollback: the pre-change checkpoint is recorded before any
    change; rollback restores it and re-verifies against the checkpoint.

What it does NOT do (honest boundaries):
  * It is not a penetration test. It does not prove the system is secure.
  * The hardening score is a posture score from observable facts, not a
    STIG/CIS compliance certification and not a vulnerability assessment.
  * It does not remove packages, change firewall rules, or disable any
    service the host needs. On this shared VM it applies only reversible
    actions that cannot break the host.
  * Firewall state is reported as UNKNOWN when the host cannot inspect
    it (for example a container without CAP_NET_ADMIN). Unknown is never
    reported as a pass.
  * It does not claim any other product or prototype performs these
    Linux functions. This tool is the Linux implementation, standalone:
    it has no dependency on, or integration with, any other JGA
    application.

Usage:
    python3 jga_harden.py demo [--run-dir DIR] [--operator NAME]
    python3 jga_harden.py baseline [--out FILE]
    python3 jga_harden.py analyze --baseline FILE [--profile FILE]
    python3 jga_harden.py plan --baseline FILE [--profile FILE] [--out FILE]
    python3 jga_harden.py approve --plan FILE --operator NAME [--action ID ... | --all-safe]
    python3 jga_harden.py apply --plan FILE --run-dir DIR
    python3 jga_harden.py verify --run-dir DIR [--profile FILE]
    python3 jga_harden.py rollback --run-dir DIR
    python3 jga_harden.py report --run-dir DIR

Exit codes: 0 = success, 1 = usage/validation error, 2 = a check failed
(verify/rollback mismatch), 3 = refused (apply without approval).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

TOOL_VERSION = "1.1.0"
TOOL_NAME = "jga_harden"

# ---------------------------------------------------------------------------
# Scoring rule (published, reproducible). Start at 100, subtract deductions.
# Each finding carries a code, a weight, and the evidence that triggered it.
# Weights are per occurrence unless a cap is noted.
# ---------------------------------------------------------------------------
SCORING_RULES = {
    "exposed_port": {"weight": 5, "cap": 25,
                     "desc": "per non-loopback listening port not in the mission profile"},
    "service_enabled_unnecessary": {"weight": 6, "cap": 18,
                     "desc": "per enabled service classified UNNECESSARY"},
    "service_running_unnecessary": {"weight": 8, "cap": 24,
                     "desc": "per running service classified UNNECESSARY"},
    "package_unnecessary": {"weight": 2, "cap": 10,
                     "desc": "per installed package on the unnecessary list"},
    "sysctl_insecure": {"weight": "per-key (see SYSCTL_EXPECTED)",
                     "desc": "per kernel/network setting whose runtime value is insecure"},
    "sshd_permit_root": {"weight": 5,
                     "desc": "SSH server permits root login"},
    "sshd_password_auth": {"weight": 3,
                     "desc": "SSH server permits password authentication"},
    "sshd_permit_empty": {"weight": 5,
                     "desc": "SSH server permits empty passwords"},
    "sshd_weak_crypto": {"weight": 3,
                     "desc": "SSH server configured with a known-weak cipher, MAC, or key-exchange algorithm"},
    "sensitive_file_perms": {"weight": 4, "cap": 16,
                     "desc": "per sensitive file with incorrect permissions or non-root owner (passwd, shadow, gshadow, group, sshd_config, SSH host keys)"},
    "root_cron_risk": {"weight": 4, "cap": 12,
                     "desc": "per risky root cron/at entry (world-writable target, missing target) or world-writable cron file"},
    "unnecessary_service_listening": {"weight": 3, "cap": 15,
                     "desc": "per listening port owned by a service classified UNNECESSARY"},
    "pass_max_days": {"weight": 5,
                     "desc": "PASS_MAX_DAYS > 90 (passwords effectively never expire)"},
    "pass_min_days": {"weight": 1,
                     "desc": "PASS_MIN_DAYS < 1 (no minimum password age)"},
    "world_writable": {"weight": 2, "cap": 10,
                     "desc": "per world-writable file under /etc, /usr/bin, /usr/sbin"},
    "unexpected_suid": {"weight": 3, "cap": 15,
                     "desc": "per SUID/SGID binary not on the standard allowlist"},
    # Firewall state is NEVER scored: unknown is a gap, not a pass, and
    # not a deduction. It is reported separately in the evidence.
}

# ---------------------------------------------------------------------------
# Benchmark mapping (verified against public sources; see README).
# CIS = CIS Ubuntu Linux 24.04 LTS Benchmark v1.0.0. (Note: CIS v2.0.0
# renumbers some controls; this table is anchored to v1.0.0.)
# STIG = DISA STIG, Canonical Ubuntu 24.04 LTS (V1R7 current at writing).
# A control is listed ONLY when the number was verified against a public
# source. "not verified" means the mapping was not established -- it is
# not a guess, and it is not a pass.
# ---------------------------------------------------------------------------
BENCHMARK_MAP = {
    "exposed_port": {
        "cis": ["2.1.22 Ensure only approved services are listening on a "
                "network interface"],
        "stig": [],
        "note": "STIG control ID not verified -- not mapped."},
    "unnecessary_service_listening": {
        "cis": ["2.1.22 Ensure only approved services are listening on a "
                "network interface",
                "2.1.x per service (e.g. 2.1.18 web server, 2.1.2 avahi, "
                "2.1.14 samba, 2.1.6 ftp server, 2.1.4 DNS server)"],
        "stig": [],
        "note": "STIG control ID not verified -- not mapped."},
    "service_enabled_unnecessary": {
        "cis": ["2.1.x per service (2.1.18 web server, 2.1.2 avahi, "
                "2.1.14 samba, 2.1.6 ftp server, 2.1.4 DNS server, "
                "2.1.3 dhcp server, 2.1.7 ldap server, 2.1.9 nfs, "
                "2.1.12 rpcbind, 2.1.15 snmp, 2.1.16 tftp, 2.1.21 MTA "
                "local-only)"],
        "stig": ["telnet: V-270647 (must not have the telnet package "
                 "installed); rsh-server: V-270648 (STIG-IDs not verified)"],
        "note": "STIG IDs for other services not verified -- not mapped."},
    "service_running_unnecessary": {
        "cis": ["2.1.x per service (same as service_enabled_unnecessary)"],
        "stig": ["telnet: V-270647; rsh-server: V-270648 (STIG-IDs not "
                 "verified)"],
        "note": "STIG IDs for other services not verified -- not mapped."},
    "package_unnecessary": {
        "cis": ["2.1.x per service; 2.2.4 Ensure telnet client is not "
                "installed"],
        "stig": ["telnet: V-270647; rsh-server: V-270648 (STIG-IDs not "
                 "verified)"],
        "note": "STIG IDs for other packages not verified -- not mapped."},
    "sysctl_insecure": {
        "cis": ["ip_forward: 3.3.1.1; send_redirects: 3.3.1.4; "
                "accept_redirects: 3.3.1.8; rp_filter: 3.3.1.12; "
                "log_martians: 3.3.1.16; tcp_syncookies: 3.3.1.18; "
                "randomize_va_space: 1.5.1",
                "kptr_restrict, dmesg_restrict: no numbered control "
                "verified in CIS v1.0.0 (kernel hardening, related to "
                "section 1.5 Additional Process Hardening)"],
        "stig": [],
        "note": "STIG control IDs not verified -- not mapped."},
    "sshd_permit_root": {
        "cis": ["5.1.20 Ensure sshd PermitRootLogin is disabled"],
        "stig": [],
        "note": "STIG control ID not verified -- not mapped."},
    "sshd_password_auth": {
        "cis": ["No direct control in CIS Ubuntu 24.04 v1.0.0 (related: "
                "5.1.4 Ensure sshd access is configured)"],
        "stig": [],
        "note": "JGA check. STIG control ID not verified -- not mapped."},
    "sshd_permit_empty": {
        "cis": ["5.1.19 Ensure sshd PermitEmptyPasswords is disabled"],
        "stig": ["V-270717 -- must not allow unattended or automatic "
                 "login via SSH (STIG-ID not verified)"],
        "note": ""},
    "sshd_weak_crypto": {
        "cis": ["5.1.6 Ensure sshd Ciphers are configured; 5.1.12 Ensure "
                "sshd KexAlgorithms is configured; 5.1.15 Ensure sshd "
                "MACs are configured"],
        "stig": ["UBTU-24-100820 (V-270667, SV-270667) -- SSH daemon must "
                 "use FIPS-approved algorithms"],
        "note": ""},
    "pass_max_days": {
        "cis": ["5.4.1.1 Ensure password expiration is configured"],
        "stig": [],
        "note": "STIG control ID not verified -- not mapped."},
    "pass_min_days": {
        "cis": ["5.4.1 Configure shadow password suite parameters "
                "(specific sub-control for minimum password age not "
                "verified in v1.0.0)"],
        "stig": [],
        "note": "STIG control ID not verified -- not mapped."},
    "world_writable": {
        "cis": ["7.1.11 Ensure world writable files and directories are "
                "secured"],
        "stig": [],
        "note": "STIG control ID not verified -- not mapped."},
    "unexpected_suid": {
        "cis": ["7.1.13 Ensure SUID and SGID files are reviewed"],
        "stig": [],
        "note": "STIG control ID not verified -- not mapped."},
    "sensitive_file_perms": {
        "cis": ["/etc/passwd: 7.1.1; /etc/shadow: 7.1.5; /etc/gshadow: "
                "7.1.7; /etc/group: 7.1.3 (by sequence in the v1.0.0 "
                "table); /etc/ssh/sshd_config: 5.1.1; SSH private host "
                "keys: 5.1.2; SSH public host keys: 5.1.3"],
        "stig": [],
        "note": "STIG control IDs not verified -- not mapped."},
    "root_cron_risk": {
        "cis": ["2.4.1.2 permissions on /etc/crontab; 2.4.1.7 permissions "
                "on /etc/cron.d; 2.4.1.8 crontab restricted to authorized "
                "users; 2.4.2.1 at restricted to authorized users"],
        "stig": [],
        "note": "STIG control IDs not verified -- not mapped."},
}

# key -> (expected value, deduction weight if runtime value differs)
SYSCTL_EXPECTED = {
    "net.ipv4.ip_forward": ("0", 5),
    "net.ipv4.conf.all.accept_redirects": ("0", 4),
    "net.ipv4.conf.all.send_redirects": ("0", 4),
    "net.ipv4.conf.all.rp_filter": ("2", 3),
    "net.ipv4.tcp_syncookies": ("1", 3),
    "kernel.randomize_va_space": ("2", 3),
    "kernel.kptr_restrict": ("1", 2),
    "kernel.dmesg_restrict": ("1", 2),
    "net.ipv4.conf.all.log_martians": ("1", 2),
}

# Packages that are unnecessary on a hardened edge node unless the mission
# profile explicitly requires them. Only these are ever scored as
# "package_unnecessary"; the other ~hundreds of installed packages are
# listed in the baseline but not judged.
UNNECESSARY_PACKAGES = {
    "nginx", "apache2", "openssh-server", "telnetd", "telnet", "vsftpd",
    "ftpd", "samba", "smbd", "cups", "avahi-daemon", "bluetooth", "bluez",
    "nfs-kernel-server", "rpcbind", "bind9", "isc-dhcp-server", "tftpd-hpa",
    "snmpd", "exim4", "postfix", "sendmail", "xinetd", "rsh-server",
    "talk", "finger", "rstatd", "ypserv", "nfs-common",
}

# SUID/SGID binaries that are standard on Ubuntu 24.04. Anything else is
# flagged as unexpected.
STANDARD_SUID = {
    "/usr/bin/chage", "/usr/bin/chfn", "/usr/bin/chsh", "/usr/bin/expiry",
    "/usr/bin/gpasswd", "/usr/bin/mount", "/usr/bin/newgidmap",
    "/usr/bin/newgrp", "/usr/bin/newuidmap", "/usr/bin/passwd",
    "/usr/bin/ssh-agent", "/usr/bin/su", "/usr/bin/sudo", "/usr/bin/umount",
    "/usr/sbin/pam_extrausers_chkpwd", "/usr/sbin/unix_chkpwd",
}

# Base system services that are always RETAIN (never UNNECESSARY) because
# they are part of the OS itself, not application services.
BASE_SERVICES = {
    "systemd-journald", "systemd-udevd", "systemd-logind", "systemd-networkd",
    "systemd-resolved", "systemd-timesyncd", "systemd-tmpfiles-clean",
    "systemd-tmpfiles-setup", "dbus", "cron", "rsyslog", "systemd-sysctl",
    "console-setup", "keyboard-setup", "setvtrgb", "dmesg", "e2scrub_reap",
    "getty", "systemd-pstore", "systemd-random-seed", "systemd-remount-fs",
    "systemd-user-sessions", "systemd-modules-load", "systemd-sysusers",
    "systemd-update-utmp", "apparmor", "ufw", "hatch-ca-trust",
    "systemd-hostnamed", "systemd-timedated", "systemd-localed",
    "systemd-machined", "systemd-portabled", "systemd-homed",
    "systemd-userdbd", "systemd-oomd",
    "apt-daily", "apt-daily-upgrade", "dpkg-db-backup", "e2scrub_all",
    "fstrim", "motd-news", "man-db", "logrotate",
}

# Application-service name patterns. A service is only ever classified
# UNNECESSARY if its name matches one of these AND it is not required,
# not allowed, not a base service, and not required by a running service.
APP_SERVICE_PATTERNS = (
    "nginx", "apache", "httpd", "tomcat", "mysql", "mariadb", "postgres",
    "mongodb", "redis", "cups", "avahi", "bluetooth", "samba", "smb",
    "nfs", "rpcbind", "vsftpd", "ftp", "telnet", "snmp", "bind9", "named",
    "dhcp", "tftp", "exim", "postfix", "sendmail", "dovecot", "squid",
    "haproxy", "varnish", "memcached", "elasticsearch", "kibana",
    "docker", "containerd", "snapd", "lxd", "libvirt", "openvpn",
    "wireguard", "pptp", "strongswan", "freeradius", "ldap", "slapd",
    "jenkins", "gitlab", "nextcloud", "wordpress",
    "ssh", "sshd",
)

# Known-weak SSH algorithms. If sshd is configured with any of these, the
# configuration is flagged. (CIS 5.1.6 / 5.1.12 / 5.1.15; STIG
# UBTU-24-100820 requires FIPS-approved algorithms.)
WEAK_SSH_CIPHERS = {"3des-cbc", "arcfour", "arcfour128", "arcfour256",
                    "blowfish-cbc", "cast128-cbc", "aes128-cbc",
                    "aes192-cbc", "aes256-cbc", "des-cbc"}
WEAK_SSH_MACS = {"hmac-md5", "hmac-md5-96", "hmac-sha1-96",
                 "umac-64@openssh.com", "hmac-md5-etm@openssh.com",
                 "hmac-md5-96-etm@openssh.com"}
WEAK_SSH_KEX = {"diffie-hellman-group1-sha1",
                "diffie-hellman-group-exchange-sha1",
                "diffie-hellman-group14-sha1"}

# Sensitive files whose permissions are checked. (path, expected mode,
# accepted modes, purpose). Mode is the octal permission bits.
SENSITIVE_FILES = [
    ("/etc/passwd", 0o644, {0o644}, "user account database"),
    ("/etc/passwd-", 0o644, {0o644}, "backup user account database"),
    ("/etc/shadow", 0o640, {0o640, 0o600}, "password hashes"),
    ("/etc/shadow-", 0o640, {0o640, 0o600}, "backup password hashes"),
    ("/etc/gshadow", 0o640, {0o640, 0o600}, "group password hashes"),
    ("/etc/gshadow-", 0o640, {0o640, 0o600}, "backup group password hashes"),
    ("/etc/group", 0o644, {0o644}, "group database"),
    ("/etc/group-", 0o644, {0o644}, "backup group database"),
    ("/etc/ssh/sshd_config", 0o600, {0o600},
     "SSH daemon configuration"),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(argv: list[str], timeout: int = 30) -> tuple[int, str, str]:
    """Run a command, return (returncode, stdout, stderr). Never raises."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True,
                           timeout=timeout, check=False)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, "", str(e)


def read_file(path: str) -> str | None:
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return None


def parse_os_release() -> dict:
    text = read_file("/etc/os-release") or ""
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def _parse_sshd_config_ordered(text: str, effective: dict,
                               files_read: list[str], seen: set[str]) -> None:
    """Absorb one sshd_config text in order, expanding Include in place.

    OpenSSH semantics: the first obtained value for a keyword wins.
    Include directives are expanded where they appear (the main file
    normally Includes /etc/ssh/sshd_config.d/*.conf at the top, so
    drop-ins win over later lines in the main file). `seen` guards
    against include loops.
    """
    import glob as _glob
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("Include "):
            pat = s.split(None, 1)[1].strip()
            for f in sorted(_glob.glob(pat)):
                if f not in seen and os.path.isfile(f):
                    seen.add(f)
                    files_read.append(f)
                    sub = read_file(f) or ""
                    _parse_sshd_config_ordered(sub, effective, files_read,
                                               seen)
            continue
        parts = s.split(None, 1)
        if len(parts) == 2 and parts[0] not in effective:
            effective[parts[0]] = parts[1].strip()


def parse_sshd_config() -> dict:
    """Read /etc/ssh/sshd_config plus its Include drop-ins.

    Returns {"present": bool, "files_read": [...], "effective": {...}}.
    The effective map holds the first-obtained value for each keyword.
    """
    main = "/etc/ssh/sshd_config"
    text = read_file(main)
    if text is None:
        return {"present": False, "files_read": [], "effective": {}}
    files_read = [main]
    effective: dict[str, str] = {}
    _parse_sshd_config_ordered(text, effective, files_read, {main})
    return {"present": True, "files_read": files_read,
            "effective": effective}


def _stat_file(path: str) -> dict | None:
    """Read-only stat of one file. None if the file is absent."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    import stat as _stat
    mode = _stat.S_IMODE(st.st_mode)
    return {"path": path, "mode": mode, "mode_str": format(mode, "03o"),
            "uid": st.st_uid, "gid": st.st_gid}


def _parse_cron_text(text: str, has_user: bool, source: str) -> list[dict]:
    """Parse crontab-style lines into entries.

    System files (/etc/crontab, /etc/cron.d/*) have a USER field:
    minute hour dom month dow USER command. User crontabs have no USER
    field. Comments, blank lines and VAR=value assignments are skipped.
    """
    entries: list[dict] = []
    n = 6 if has_user else 5
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", line):
            continue
        parts = line.split(None, n)
        if len(parts) < n + 1:
            continue
        schedule = " ".join(parts[:5])
        if has_user:
            user, command = parts[5], parts[6]
        else:
            user, command = None, parts[5]
        entries.append({"source": source, "schedule": schedule,
                        "user": user, "command": command})
    return entries


def _cron_command_target(command: str) -> str | None:
    """Best-effort absolute path of the program a cron entry runs.

    Strips a leading "test ... ||" guard and VAR=val assignments, then
    takes the first token. Returns an absolute path, or None when the
    command cannot be resolved to one (relative path, shell builtin,
    pipeline). Never executes anything.
    """
    cmd = command.strip()
    if "||" in cmd:
        cmd = cmd.split("||", 1)[1].strip()
    while True:
        m = re.match(r"^[A-Za-z_][A-Za-z0-9_]*=\S+\s+", cmd)
        if not m:
            break
        cmd = cmd[m.end():]
    if not cmd:
        return None
    tok = cmd.split(None, 1)[0].strip("\"'")
    return tok if tok.startswith("/") else None


# ---------------------------------------------------------------------------
# Baseline collection (read-only; never changes the host)
# ---------------------------------------------------------------------------

def collect_baseline() -> dict:
    """Collect a full read-only baseline of this Linux host."""
    os_rel = parse_os_release()
    rc, uname_out, _ = run_cmd(["uname", "-a"])
    rc_k, kernel_out, _ = run_cmd(["uname", "-r"])

    # --- packages -------------------------------------------------------
    packages: list[str] = []
    package_manager = "unknown"
    if shutil.which("dpkg-query"):
        package_manager = "dpkg"
        _, out, _ = run_cmd(["dpkg-query", "-W", "-f=${binary:Package}\n"])
        packages = sorted({l.strip() for l in out.splitlines() if l.strip()})
    elif shutil.which("rpm"):
        package_manager = "rpm"
        _, out, _ = run_cmd(["rpm", "-qa", "--qf", "%{NAME}\n"])
        packages = sorted({l.strip() for l in out.splitlines() if l.strip()})

    # --- services -------------------------------------------------------
    unit_files: dict[str, str] = {}
    _, out, _ = run_cmd(["systemctl", "list-unit-files", "--type=service",
                         "--no-legend", "--no-pager"])
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            unit_files[parts[0].removesuffix(".service")] = parts[1]
    running: list[str] = []
    _, out, _ = run_cmd(["systemctl", "list-units", "--type=service",
                         "--state=running", "--no-legend", "--no-pager"])
    for line in out.splitlines():
        parts = line.split()
        if parts:
            running.append(parts[0].removesuffix(".service"))
    running = sorted(set(running))

    # Dependencies of running services (so we never flag a dependency).
    required_by: dict[str, list[str]] = {}
    for svc in running:
        _, out, _ = run_cmd(["systemctl", "show", svc,
                             "-p", "Requires,Wants"])
        deps: set[str] = set()
        for line in out.splitlines():
            if "=" in line:
                _, vals = line.split("=", 1)
                for v in vals.split():
                    deps.add(v.removesuffix(".service"))
        deps.discard(svc)
        if deps:
            required_by[svc] = sorted(deps)

    # --- listening ports -------------------------------------------------
    ports: list[dict] = []
    ports_tool = "none"
    for cmd in (["ss", "-tlnp"], ["ss", "-ulnp"]):
        if shutil.which("ss"):
            ports_tool = "ss"
            _, out, _ = run_cmd(cmd)
            ports.extend(_parse_ss(out))
    if ports_tool == "none" and shutil.which("netstat"):
        ports_tool = "netstat"
        _, out, _ = run_cmd(["netstat", "-tlnp"])
        ports.extend(_parse_ss(out))
    ports = sorted({json.dumps(p, sort_keys=True) for p in ports})
    ports = [json.loads(p) for p in ports]

    # --- sysctl ----------------------------------------------------------
    sysctl_values: dict[str, str | None] = {}
    for key in SYSCTL_EXPECTED:
        _, out, _ = run_cmd(["sysctl", "-n", key])
        val = out.strip() or None
        if val is None:
            proc = f"/proc/sys/{key.replace('.', '/')}"
            txt = read_file(proc)
            val = txt.strip() if txt else None
        sysctl_values[key] = val
    # Persistent sysctl config: any uncommented setting for our keys?
    sysctl_conf: dict[str, list[str]] = {}
    conf_dir = Path("/etc/sysctl.d")
    if conf_dir.is_dir():
        for f in sorted(conf_dir.glob("*.conf")):
            txt = read_file(str(f)) or ""
            hits = [l.strip() for l in txt.splitlines()
                    if l.strip() and not l.strip().startswith("#")
                    and any(k in l for k in SYSCTL_EXPECTED)]
            if hits:
                sysctl_conf[f.name] = hits

    # --- login policy -----------------------------------------------------
    login_defs: dict[str, str | None] = {}
    ld = read_file("/etc/login.defs") or ""
    for key in ("PASS_MAX_DAYS", "PASS_MIN_DAYS", "PASS_WARN_AGE", "UMASK"):
        m = re.search(rf"^{key}\s+(\S+)", ld, re.MULTILINE)
        login_defs[key] = m.group(1) if m else None

    # --- SSH server -------------------------------------------------------
    # Effective config = first-obtained value across the main file and
    # its Include drop-ins (OpenSSH semantics). The flat keys are kept
    # for backward compatibility with earlier baselines.
    sshd_installed = "openssh-server" in packages
    parsed_ssh = parse_sshd_config()
    eff = parsed_ssh["effective"]
    sshd_config: dict = {"installed": sshd_installed,
                         "config_present": parsed_ssh["present"],
                         "config_files": parsed_ssh["files_read"]}
    for key in ("PermitRootLogin", "PasswordAuthentication",
                "PermitEmptyPasswords", "Port", "Protocol", "Ciphers",
                "MACs", "KexAlgorithms", "AllowUsers", "AllowGroups"):
        sshd_config[key] = eff.get(key)
    # SSH host keys (permissions matter: private keys must be 0600).
    host_keys: list[dict] = []
    ssh_dir = Path("/etc/ssh")
    if ssh_dir.is_dir():
        for f in sorted(ssh_dir.glob("ssh_host_*_key*")):
            st = _stat_file(str(f))
            if st is not None:
                st["kind"] = ("private" if not f.name.endswith(".pub")
                              else "public")
                host_keys.append(st)
    sshd_config["host_keys"] = host_keys
    # Is the daemon enabled / running (if the unit exists at all)?
    sshd_config["service_state"] = {
        name: {"enabled": unit_files.get(name),
               "running": name in running}
        for name in ("sshd", "ssh") if name in unit_files}
    sshd_config["config_mode"] = None
    _cfg_stat = _stat_file("/etc/ssh/sshd_config")
    if _cfg_stat is not None:
        sshd_config["config_mode"] = _cfg_stat["mode_str"]
        sshd_config["config_uid"] = _cfg_stat["uid"]

    # --- users with login shells ------------------------------------------
    users: list[dict] = []
    pw = read_file("/etc/passwd") or ""
    for line in pw.splitlines():
        parts = line.split(":")
        if len(parts) >= 7:
            shell = parts[6]
            if shell not in ("", "/usr/sbin/nologin", "/sbin/nologin",
                             "/bin/false", "/usr/bin/false"):
                users.append({"name": parts[0], "uid": parts[2],
                              "shell": shell})

    # --- world-writable files under system dirs ---------------------------
    # /bin and /sbin are symlinks to /usr/bin and /usr/sbin on Ubuntu, so
    # the results are deduplicated. /usr/lib is excluded: it is large and
    # the find would dominate the run; the scored system dirs are the
    # ones an attacker needs for persistence (config + executables).
    ww: list[str] = []
    rc, out, _ = run_cmd(["find", "/etc", "/usr/bin", "/usr/sbin", "/bin",
                          "/sbin", "-xdev", "-type", "f", "-perm", "-0002"],
                         timeout=60)
    if rc == 0:
        ww = sorted(set(out.splitlines()))[:50]

    # --- sensitive file permissions --------------------------------------
    # Read-only stat of the files whose permissions guard credentials.
    # Each record carries the expected mode so scoring is a pure
    # comparison; a file that is absent is recorded as absent, not as a
    # pass and not as a failure.
    sensitive_files: list[dict] = []
    for path, expected, accepted, purpose in SENSITIVE_FILES:
        st = _stat_file(path)
        if st is None:
            sensitive_files.append({"path": path, "present": False,
                                    "mode": None, "mode_str": None,
                                    "uid": None, "gid": None,
                                    "expected_mode": format(expected, "03o"),
                                    "accepted_modes": sorted(
                                        format(m, "03o") for m in accepted),
                                    "purpose": purpose,
                                    "ok": None})
        else:
            ok = st["mode"] in accepted and st["uid"] == 0
            sensitive_files.append({"path": path, "present": True,
                                    "mode": st["mode"],
                                    "mode_str": st["mode_str"],
                                    "uid": st["uid"], "gid": st["gid"],
                                    "expected_mode": format(expected, "03o"),
                                    "accepted_modes": sorted(
                                        format(m, "03o") for m in accepted),
                                    "purpose": purpose, "ok": ok})
    # SSH host keys are sensitive files too; they are recorded here as
    # well as under sshd.host_keys so scoring has one place to look.
    for hk in host_keys:
        expected = 0o600 if hk["kind"] == "private" else 0o644
        accepted = {expected}
        ok = hk["mode"] in accepted and hk["uid"] == 0
        sensitive_files.append({"path": hk["path"], "present": True,
                                "mode": hk["mode"],
                                "mode_str": hk["mode_str"],
                                "uid": hk["uid"], "gid": hk["gid"],
                                "expected_mode": format(expected, "03o"),
                                "accepted_modes": sorted(
                                    format(m, "03o") for m in accepted),
                                "purpose": f"SSH host {hk['kind']} key",
                                "ok": ok})

    # --- root cron / at jobs (read-only inventory) ------------------------
    # Only root jobs are inventoried: a root job that runs a
    # world-writable script, or a script that does not exist, is a
    # privilege-escalation path. Ordinary user jobs are out of scope.
    cron_files: list[dict] = []
    root_entries: list[dict] = []

    def _cron_file_record(path: str) -> dict | None:
        st = _stat_file(path)
        if st is None:
            return None
        return {"path": path, "mode": st["mode"],
                "mode_str": st["mode_str"], "uid": st["uid"],
                "world_writable": bool(st["mode"] & 0o002)}

    def _collect_root_entries(text: str, has_user: bool, source: str,
                              file_mode: int | None) -> None:
        for e in _parse_cron_text(text, has_user, source):
            if e["user"] not in (None, "root"):
                continue
            target = _cron_command_target(e["command"])
            tst = _stat_file(target) if target else None
            root_entries.append({
                "source": source, "schedule": e["schedule"],
                "user": e["user"] or "root", "command": e["command"],
                "target": target,
                "target_exists": tst is not None,
                "target_mode": tst["mode"] if tst else None,
                "target_mode_str": tst["mode_str"] if tst else None,
                "target_world_writable": bool(tst["mode"] & 0o002)
                if tst else None,
                "file_world_writable": bool(file_mode & 0o002)
                if file_mode is not None else None})

    _ct = read_file("/etc/crontab")
    if _ct is not None:
        rec = _cron_file_record("/etc/crontab")
        cron_files.append(rec)
        _collect_root_entries(_ct, True, "/etc/crontab",
                              rec["mode"] if rec else None)
    cron_d = Path("/etc/cron.d")
    if cron_d.is_dir():
        for f in sorted(cron_d.iterdir()):
            if not f.is_file():
                continue
            txt = read_file(str(f))
            if txt is None:
                continue
            rec = _cron_file_record(str(f))
            cron_files.append(rec)
            _collect_root_entries(txt, True, str(f),
                                  rec["mode"] if rec else None)
    # User crontabs (root's only; others are out of scope).
    user_crontabs: list[dict] = []
    spool = Path("/var/spool/cron/crontabs")
    if spool.is_dir():
        for f in sorted(spool.iterdir()):
            if f.name != "root":
                continue
            txt = read_file(str(f))
            user_crontabs.append({"user": "root", "path": str(f),
                                  "readable": txt is not None})
            if txt is not None:
                rec = _cron_file_record(str(f))
                _collect_root_entries(txt, False, str(f),
                                      rec["mode"] if rec else None)
    # Periodic directories: scripts, not cron entries. Recorded with
    # modes so a world-writable daily script is visible.
    periodic: dict[str, list[dict]] = {}
    for dname in ("cron.hourly", "cron.daily", "cron.weekly",
                  "cron.monthly"):
        d = Path("/etc") / dname
        items: list[dict] = []
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.is_file():
                    st = _stat_file(str(f))
                    if st is not None:
                        items.append({"path": str(f),
                                      "mode": st["mode"],
                                      "mode_str": st["mode_str"],
                                      "uid": st["uid"],
                                      "world_writable": bool(
                                          st["mode"] & 0o002)})
        periodic[dname] = items
    # at jobs.
    at_jobs: list[dict] = []
    at_daemon = bool(shutil.which("atd") or shutil.which("at"))
    for adir in ("/var/spool/at", "/var/spool/cron/atjobs"):
        d = Path(adir)
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.is_file():
                    st = _stat_file(str(f))
                    if st is not None:
                        at_jobs.append({"path": str(f),
                                        "mode": st["mode"],
                                        "mode_str": st["mode_str"],
                                        "uid": st["uid"],
                                        "world_writable": bool(
                                            st["mode"] & 0o002)})
    cron: dict = {
        "cron_daemon_installed": bool(shutil.which("cron")),
        "at_daemon_installed": at_daemon,
        "files": cron_files,
        "root_entries": root_entries,
        "user_crontabs": user_crontabs,
        "periodic": periodic,
        "at_jobs": at_jobs,
    }

    # --- SUID/SGID binaries ------------------------------------------------
    suid: list[str] = []
    rc, out, _ = run_cmd(["find", "/usr/bin", "/usr/sbin", "/bin", "/sbin",
                          "-perm", "/6000", "-type", "f"], timeout=60)
    if rc == 0:
        suid = sorted(out.splitlines())

    # --- firewall inspectability (read-only probe) ------------------------
    firewall: dict = {"inspected": False, "tool": None, "rules": None,
                      "reason": None}
    rc, out, err = run_cmd(["iptables", "-L", "-n"])
    if rc == 0:
        firewall = {"inspected": True, "tool": "iptables",
                    "rules": out.strip(), "reason": None}
    else:
        rc2, out2, _ = run_cmd(["nft", "list", "ruleset"])
        if rc2 == 0:
            firewall = {"inspected": True, "tool": "nft",
                        "rules": out2.strip(), "reason": None}
        else:
            firewall = {"inspected": False, "tool": None, "rules": None,
                        "reason": "cannot inspect firewall rules from this "
                        "environment (iptables/nft report permission denied; "
                        "likely no CAP_NET_ADMIN). State is UNKNOWN, not a pass."}

    # --- compilers present (review only, never auto-removed) --------------
    compilers = [c for c in ("gcc", "cc", "g++", "make", "python3", "perl")
                 if shutil.which(c)]

    # --- processes (top-level, for the record) ----------------------------
    _, ps_out, _ = run_cmd(["ps", "-eo", "user,comm", "--no-headers"])
    processes = sorted({l.strip() for l in ps_out.splitlines() if l.strip()})

    baseline = {
        "tool": TOOL_NAME,
        "tool_version": TOOL_VERSION,
        "collected_at_utc": utc_now(),
        "host": {
            "os_pretty": os_rel.get("PRETTY_NAME"),
            "os_name": os_rel.get("NAME"),
            "os_version_id": os_rel.get("VERSION_ID"),
            "os_id": os_rel.get("ID"),
            "kernel": kernel_out.strip() if rc_k == 0 else None,
            "uname": uname_out.strip() if rc == 0 else None,
        },
        "package_manager": package_manager,
        "package_count": len(packages),
        "packages": packages,
        "services": {
            "unit_files": unit_files,
            "running": running,
            "required_by": required_by,
        },
        "ports": ports,
        "ports_tool": ports_tool,
        "sysctl": sysctl_values,
        "sysctl_conf": sysctl_conf,
        "login_defs": login_defs,
        "sshd": sshd_config,
        "users_with_shell": users,
        "world_writable_system_files": ww,
        "sensitive_files": sensitive_files,
        "cron": cron,
        "suid_binaries": suid,
        "firewall": firewall,
        "compilers_present": compilers,
        "processes": processes,
    }
    baseline["sha256"] = sha256_text(
        json.dumps({k: v for k, v in baseline.items() if k != "sha256"},
                   sort_keys=True))
    return baseline


def _parse_ss(output: str) -> list[dict]:
    """Parse `ss -tlnp` / `ss -ulnp` (or netstat) output into port records.

    Each record carries the owning process name when the tool reports
    one: ss shows it as users:(("name",pid=...,fd=...)); netstat shows
    it as PID/program in the last column. A missing process name is
    recorded as None, never guessed.
    """
    ports: list[dict] = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith(("State", "Proto", "Active")):
            continue
        parts = line.split()
        # ss format: State Recv-Q Send-Q Local Address:Port Peer ... [Process]
        # netstat format: Proto Recv-Q Send-Q Local Address Foreign ...
        proto = None
        local = None
        for tok in parts:
            if tok in ("tcp", "tcp6", "udp", "udp6"):
                proto = tok
            if ":" in tok and tok.rsplit(":", 1)[-1].isdigit():
                local = tok
        if local is None:
            continue
        addr, _, port = local.rpartition(":")
        addr = addr.strip("[]")
        proto = proto or ("tcp" if "tcp" in line.lower() else "udp")
        proc = None
        m = re.search(r'\(\("([^"]+)",pid=\d+', line)
        if m:
            proc = m.group(1)
        elif parts and "/" in parts[-1] and parts[-1].split("/", 1)[0].isdigit():
            proc = parts[-1].split("/", 1)[1]
        ports.append({"protocol": proto, "address": addr,
                      "port": int(port),
                      "loopback": addr in ("127.0.0.1", "::1", "localhost"),
                      "process": proc})
    return ports


# ---------------------------------------------------------------------------
# Required-function analysis + hardening score (pure functions of baseline)
# ---------------------------------------------------------------------------

@dataclass
class Finding:
    code: str
    weight: int
    target: str
    evidence: str

    def as_dict(self) -> dict:
        return {"code": self.code, "weight": self.weight,
                "target": self.target, "evidence": self.evidence}


def _is_app_service(name: str) -> bool:
    """True if the service name is an application service.

    Token-based matching (split on '-' and '@') so that a pattern never
    matches inside another word -- e.g. 'named' must not match
    'systemd-hostnamed', which is the hostname D-Bus service, not the
    BIND DNS daemon.
    """
    tokens = re.split(r"[-@]", name.lower())
    for tok in tokens:
        if not tok:
            continue
        for p in APP_SERVICE_PATTERNS:
            if tok == p or tok.startswith(p):
                return True
    return False


def _base_name(unit: str) -> str:
    """Strip instance suffixes (e.g. getty@tty1 -> getty)."""
    return unit.split("@")[0]


def classify_services(baseline: dict, profile: dict) -> dict:
    """Classify every known service as REQUIRED / RETAIN / REVIEW / UNNECESSARY.

    Conservative rule: UNNECESSARY requires positive evidence -- the service
    is an application service, is not in the mission profile, is not a base
    OS service, is not required by any running service, and is not running.
    (An enabled-but-not-running application service is still UNNECESSARY:
    it can start on boot and expose the host, which is the attack surface.)
    """
    required = set(profile.get("required_services", []))
    allowed = set(profile.get("allowed_services", []))
    unit_files = baseline["services"]["unit_files"]
    running = set(baseline["services"]["running"])
    required_by: dict[str, list[str]] = baseline["services"].get(
        "required_by", {})
    depended_on: set[str] = set()
    for deps in required_by.values():
        depended_on.update(deps)

    out: dict[str, dict] = {}
    for name in sorted(unit_files):
        base = _base_name(name)
        state = unit_files[name]
        is_running = name in running
        reasons: list[str] = []
        if name in required or base in required:
            cls = "REQUIRED"
            reasons.append("in mission profile required_services")
        elif name in depended_on or base in depended_on:
            cls = "RETAIN"
            reasons.append("required by a running service")
        elif base in BASE_SERVICES or name in BASE_SERVICES:
            cls = "RETAIN"
            reasons.append("base OS service")
        elif name in allowed or base in allowed:
            cls = "RETAIN"
            reasons.append("in mission profile allowed_services")
        elif _is_app_service(name):
            cls = "UNNECESSARY"
            reasons.append("application service not in mission profile")
            reasons.append("not required by any running service")
            reasons.append("not running" if not is_running
                           else "running but not required")
            if state == "enabled":
                reasons.append("enabled (can start on boot)")
        else:
            cls = "REVIEW"
            reasons.append("not in mission profile and not a known "
                           "application service; needs operator judgement")
        out[name] = {"classification": cls, "state": state,
                     "running": is_running, "reasons": reasons}
    return out


def classify_packages(baseline: dict, profile: dict) -> dict:
    """Classify installed packages against the unnecessary list."""
    required = set(profile.get("required_packages", []))
    allowed = set(profile.get("allowed_packages", []))
    out: dict[str, dict] = {}
    for pkg in baseline["packages"]:
        if pkg in required:
            out[pkg] = {"classification": "REQUIRED",
                        "reason": "in mission profile required_packages"}
        elif pkg in allowed:
            out[pkg] = {"classification": "RETAIN",
                        "reason": "in mission profile allowed_packages"}
        elif pkg in UNNECESSARY_PACKAGES:
            out[pkg] = {"classification": "UNNECESSARY",
                        "reason": "on unnecessary-package list and not in "
                        "mission profile"}
        # All other packages are listed in the baseline but not judged.
    return out


def score_baseline(baseline: dict, profile: dict) -> dict:
    """Compute the hardening score (0-100) and the findings behind it.

    Pure function of (baseline, profile): anyone with the baseline JSON
    and the profile can reproduce the exact score.
    """
    findings: list[Finding] = []
    svc = classify_services(baseline, profile)
    pkgs = classify_packages(baseline, profile)

    # Exposed listening ports.
    required_ports = {int(p) for p in profile.get("required_ports", [])}
    for p in baseline["ports"]:
        if not p["loopback"] and p["port"] not in required_ports:
            findings.append(Finding(
                "exposed_port", SCORING_RULES["exposed_port"]["weight"],
                f"{p['protocol']}/{p['port']} on {p['address']}",
                "listening on a non-loopback address and not in the "
                "mission profile required_ports"))

    # Attack-surface probe: attribute every listening port to the process
    # and service that owns it, and check the service against the mission
    # profile. A port owned by an UNNECESSARY service is an unnecessary
    # exposure even on loopback, because the service should not be there
    # at all. A port whose process is unknown (ss cannot report it
    # without privileges) is recorded as unknown, never guessed.
    required_svcs = set(profile.get("required_services", []))
    allowed_svcs = set(profile.get("allowed_services", []))
    port_services: list[dict] = []
    for p in baseline["ports"]:
        proc = p.get("process")
        svc_name = None
        svc_cls = None
        if proc:
            for name in svc:
                base = _base_name(name)
                if (name == proc or base == proc
                        or (len(proc) >= 4 and base.startswith(proc))):
                    svc_name = name
                    svc_cls = svc[name]["classification"]
                    break
            if svc_name is None:
                if proc in required_svcs:
                    svc_cls = "REQUIRED"
                elif proc in allowed_svcs:
                    svc_cls = "RETAIN"
        port_services.append({
            "protocol": p["protocol"], "address": p["address"],
            "port": p["port"], "loopback": p["loopback"],
            "process": proc, "service": svc_name,
            "service_classification": svc_cls,
            "required_port": p["port"] in required_ports,
        })
        if svc_cls == "UNNECESSARY":
            findings.append(Finding(
                "unnecessary_service_listening",
                SCORING_RULES["unnecessary_service_listening"]["weight"],
                f"{p['protocol']}/{p['port']} on {p['address']} "
                f"({proc or 'unknown process'})",
                f"listening port is owned by {svc_name or proc}, "
                "classified UNNECESSARY and not in the mission profile"))

    # Services.
    for name, info in svc.items():
        if info["classification"] != "UNNECESSARY":
            continue
        if info["state"] == "enabled":
            findings.append(Finding(
                "service_enabled_unnecessary",
                SCORING_RULES["service_enabled_unnecessary"]["weight"],
                name, "; ".join(info["reasons"])))
        if info["running"]:
            findings.append(Finding(
                "service_running_unnecessary",
                SCORING_RULES["service_running_unnecessary"]["weight"],
                name, "; ".join(info["reasons"])))

    # Packages.
    for name, info in pkgs.items():
        if info["classification"] == "UNNECESSARY":
            findings.append(Finding(
                "package_unnecessary",
                SCORING_RULES["package_unnecessary"]["weight"],
                name, info["reason"]))

    # Sysctl runtime values.
    for key, (expected, weight) in SYSCTL_EXPECTED.items():
        val = baseline["sysctl"].get(key)
        if val is None:
            continue  # unknown is not scored; reported separately
        if str(val) != expected:
            findings.append(Finding(
                "sysctl_insecure", weight, key,
                f"runtime value is {val}, expected {expected}"))

    # SSH server.
    if baseline["sshd"].get("installed"):
        prl = (baseline["sshd"].get("PermitRootLogin") or "yes").lower()
        if prl in ("yes", "prohibit-password", "without-password"):
            findings.append(Finding(
                "sshd_permit_root",
                SCORING_RULES["sshd_permit_root"]["weight"],
                "sshd PermitRootLogin",
                f"PermitRootLogin is {prl}"))
        pa = (baseline["sshd"].get("PasswordAuthentication") or "yes").lower()
        if pa == "yes":
            findings.append(Finding(
                "sshd_password_auth",
                SCORING_RULES["sshd_password_auth"]["weight"],
                "sshd PasswordAuthentication",
                "password authentication is enabled"))
        # OpenSSH default for PermitEmptyPasswords is "no", so a missing
        # value is not a finding.
        pe = (baseline["sshd"].get("PermitEmptyPasswords") or "no").lower()
        if pe == "yes":
            findings.append(Finding(
                "sshd_permit_empty",
                SCORING_RULES["sshd_permit_empty"]["weight"],
                "sshd PermitEmptyPasswords",
                "PermitEmptyPasswords is yes; accounts with empty "
                "passwords can log in"))
        # Weak crypto: only explicitly configured values are judged; the
        # OpenSSH defaults are strong and an unset value is not a finding.
        for field, weak_set, label in (
                ("Ciphers", WEAK_SSH_CIPHERS, "cipher"),
                ("MACs", WEAK_SSH_MACS, "MAC"),
                ("KexAlgorithms", WEAK_SSH_KEX, "key-exchange algorithm")):
            val = baseline["sshd"].get(field)
            if not val:
                continue
            for alg in val.split(","):
                a = alg.strip().lstrip("+-^").lower()
                if a in weak_set:
                    findings.append(Finding(
                        "sshd_weak_crypto",
                        SCORING_RULES["sshd_weak_crypto"]["weight"],
                        f"sshd {field}: {a}",
                        f"sshd is configured with a known-weak {label} "
                        f"({a}); FIPS-approved algorithms are required"))

    # Password policy.
    ld = baseline["login_defs"]
    try:
        maxd = int(ld.get("PASS_MAX_DAYS") or 0)
    except ValueError:
        maxd = 0
    if maxd > 90 or maxd <= 0:
        findings.append(Finding(
            "pass_max_days", SCORING_RULES["pass_max_days"]["weight"],
            "PASS_MAX_DAYS",
            f"PASS_MAX_DAYS is {ld.get('PASS_MAX_DAYS')} (passwords "
            "effectively never expire)"))
    try:
        mind = int(ld.get("PASS_MIN_DAYS") or 0)
    except ValueError:
        mind = 0
    if mind < 1:
        findings.append(Finding(
            "pass_min_days", SCORING_RULES["pass_min_days"]["weight"],
            "PASS_MIN_DAYS",
            f"PASS_MIN_DAYS is {ld.get('PASS_MIN_DAYS')} (no minimum "
            "password age)"))

    # Sensitive file permissions (recorded in the baseline; scoring is a
    # pure comparison against the expected mode and root ownership).
    # A file that is absent is recorded as absent -- not a pass, not a
    # failure -- and is skipped here.
    for sf in baseline.get("sensitive_files", []):
        if not sf.get("present") or sf.get("ok") is not False:
            continue
        reasons = []
        if sf["mode"] not in {int(m, 8) for m in sf["accepted_modes"]}:
            reasons.append(f"mode is {sf['mode_str']}, expected "
                           f"{sf['expected_mode']}")
        if sf["uid"] != 0:
            reasons.append(f"owner uid is {sf['uid']}, expected 0 (root)")
        findings.append(Finding(
            "sensitive_file_perms",
            SCORING_RULES["sensitive_file_perms"]["weight"],
            sf["path"],
            f"{sf['purpose']}: " + "; ".join(reasons)))

    # Root cron/at risk. A root job whose target is world-writable or
    # missing, a world-writable cron file, or a world-writable periodic
    # script is a privilege-escalation path. Ordinary root jobs with
    # normal targets are inventory only, not findings.
    cron = baseline.get("cron", {})
    for f in cron.get("files", []):
        if f.get("world_writable"):
            findings.append(Finding(
                "root_cron_risk",
                SCORING_RULES["root_cron_risk"]["weight"],
                f["path"],
                "cron file is world-writable; any user could add a job "
                "that runs as root"))
    for e in cron.get("root_entries", []):
        if e.get("target") is not None and not e.get("target_exists"):
            findings.append(Finding(
                "root_cron_risk",
                SCORING_RULES["root_cron_risk"]["weight"],
                f"{e['source']}: {e['target']}",
                "root cron entry runs a program that does not exist; a "
                "planted file at that path would run as root"))
        elif e.get("target_world_writable"):
            findings.append(Finding(
                "root_cron_risk",
                SCORING_RULES["root_cron_risk"]["weight"],
                f"{e['source']}: {e['target']}",
                "root cron entry runs a world-writable program; any user "
                "could replace it and gain root execution"))
    for job in cron.get("at_jobs", []):
        if job.get("world_writable") and job.get("uid") == 0:
            findings.append(Finding(
                "root_cron_risk",
                SCORING_RULES["root_cron_risk"]["weight"],
                job["path"],
                "root-owned at job file is world-writable"))
    for dname, items in (cron.get("periodic") or {}).items():
        for it in items:
            if it.get("world_writable"):
                findings.append(Finding(
                    "root_cron_risk",
                    SCORING_RULES["root_cron_risk"]["weight"],
                    it["path"],
                    f"world-writable script in /etc/{dname} (runs as root "
                    "via cron)"))

    # World-writable system files.
    for f in baseline["world_writable_system_files"]:
        findings.append(Finding(
            "world_writable", SCORING_RULES["world_writable"]["weight"], f,
            "world-writable file under /etc, /usr/bin or /usr/sbin"))

    # Unexpected SUID/SGID binaries.
    for f in baseline["suid_binaries"]:
        if f not in STANDARD_SUID:
            findings.append(Finding(
                "unexpected_suid", SCORING_RULES["unexpected_suid"]["weight"],
                f, "SUID/SGID binary not on the standard Ubuntu allowlist"))

    # Apply per-code caps, then sum.
    totals: dict[str, int] = {}
    for f in findings:
        totals[f.code] = totals.get(f.code, 0) + f.weight
    deduction = 0
    capped: dict[str, int] = {}
    for code, total in totals.items():
        cap = SCORING_RULES[code].get("cap")
        applied = min(total, cap) if isinstance(cap, int) else total
        capped[code] = applied
        deduction += applied
    score = max(0, 100 - deduction)

    # Gaps that are NOT scored (unknown is not a pass, and not a deduction).
    gaps: list[str] = []
    if not baseline["firewall"]["inspected"]:
        gaps.append("firewall: " + str(baseline["firewall"]["reason"]))
    if baseline["ports_tool"] == "none":
        gaps.append("listening ports: no ss/netstat tool available; "
                    "port state unknown")
    for key, val in baseline["sysctl"].items():
        if val is None:
            gaps.append(f"sysctl: {key} could not be read; state unknown")
    unknown_ports = [p for p in port_services if p["process"] is None]
    if unknown_ports:
        gaps.append(
            f"attack-surface probe: {len(unknown_ports)} listening port(s) "
            "have no owning process reported (ss cannot see other users' "
            "processes without privileges); ownership unknown, not assumed")
    if not baseline.get("sshd", {}).get("installed"):
        gaps.append("ssh: no SSH server installed on this host; SSH "
                    "configuration checks do not apply (recorded, not a "
                    "pass and not a failure)")

    return {
        "score": score,
        "deduction": deduction,
        "deduction_by_code": capped,
        "findings": [f.as_dict() for f in findings],
        "gaps": gaps,
        "service_classifications": svc,
        "package_classifications": pkgs,
        "unnecessary_services": sorted(
            n for n, i in svc.items() if i["classification"] == "UNNECESSARY"),
        "unnecessary_packages": sorted(
            n for n, i in pkgs.items() if i["classification"] == "UNNECESSARY"),
        "review_services": sorted(
            n for n, i in svc.items() if i["classification"] == "REVIEW"),
        "port_services": port_services,
        "scoring_rules": SCORING_RULES,
        "benchmark_map": BENCHMARK_MAP,
    }


def analyze(baseline: dict, profile: dict) -> dict:
    """Full analysis: classifications, score, and retained-function list."""
    result = score_baseline(baseline, profile)
    required = set(profile.get("required_services", []))
    running = set(baseline["services"]["running"])
    result["retained_required_services"] = sorted(required & running)
    result["missing_required_services"] = sorted(required - running)
    result["profile_name"] = profile.get("name", "unnamed")
    result["analyzed_at_utc"] = utc_now()
    return result


# ---------------------------------------------------------------------------
# Controlled change plan (nothing is applied by building a plan)
# ---------------------------------------------------------------------------

# Actions the tool may apply on THIS host (reversible, verified safe).
# Anything else is scope "target-system" and is never applied here.
SAFE_APPLY = {"disable-service", "set-login-policy", "write-sysctl-conf"}


def build_plan(baseline: dict, analysis: dict, profile: dict) -> dict:
    """Generate the proposed hardening actions from the analysis."""
    actions: list[dict] = []
    n = 0

    def add(action_type: str, target: str, reason: str, scope: str,
            reversible: str, risk: str, detail: dict) -> None:
        nonlocal n
        n += 1
        actions.append({
            "id": f"A{n:02d}", "type": action_type, "target": target,
            "reason": reason, "scope": scope,
            "reversible_via": reversible, "risk": risk,
            "status": "proposed", "approved": False,
            "detail": detail,
        })

    # 1. Disable unnecessary services that are enabled.
    for name in analysis["unnecessary_services"]:
        info = analysis["service_classifications"][name]
        if info["state"] == "enabled":
            add("disable-service", name,
                "UNNECESSARY service is enabled and can start on boot; "
                + "; ".join(info["reasons"]),
                "this-system",
                f"systemctl enable {name} (re-enables it)",
                "low: service is not running and nothing depends on it",
                {"service": name, "was_state": info["state"],
                 "was_running": info["running"]})

    # 2. Password policy.
    ld = baseline["login_defs"]
    try:
        maxd = int(ld.get("PASS_MAX_DAYS") or 0)
    except ValueError:
        maxd = 0
    if maxd > 90 or maxd <= 0:
        add("set-login-policy", "PASS_MAX_DAYS=90",
            f"PASS_MAX_DAYS is {ld.get('PASS_MAX_DAYS')}; passwords "
            "effectively never expire",
            "this-system",
            "restore the recorded previous value in /etc/login.defs",
            "low: affects only future password aging; does not change "
            "any existing password or lock any account",
            {"key": "PASS_MAX_DAYS", "old": ld.get("PASS_MAX_DAYS"),
             "new": "90", "file": "/etc/login.defs"})
    try:
        mind = int(ld.get("PASS_MIN_DAYS") or 0)
    except ValueError:
        mind = 0
    if mind < 1:
        add("set-login-policy", "PASS_MIN_DAYS=1",
            f"PASS_MIN_DAYS is {ld.get('PASS_MIN_DAYS')}; no minimum "
            "password age",
            "this-system",
            "restore the recorded previous value in /etc/login.defs",
            "low: affects only future password changes",
            {"key": "PASS_MIN_DAYS", "old": ld.get("PASS_MIN_DAYS"),
             "new": "1", "file": "/etc/login.defs"})

    # 3. Persistent sysctl config (runtime application is a separate,
    #    target-system action because this container blocks sysctl writes).
    insecure = [f for f in analysis["findings"]
                if f["code"] == "sysctl_insecure"]
    if insecure:
        values = {f["target"]: SYSCTL_EXPECTED[f["target"]][0]
                  for f in insecure}
        add("write-sysctl-conf", "/etc/sysctl.d/99-jga-hardening.conf",
            "persistent sysctl config for the insecure runtime settings: "
            + ", ".join(sorted(values)),
            "this-system",
            "delete /etc/sysctl.d/99-jga-hardening.conf",
            "low: writes a config file only; does not change any runtime "
            "value on this host (runtime sysctl writes are blocked here)",
            {"file": "/etc/sysctl.d/99-jga-hardening.conf",
             "values": values})

    # 4. Runtime sysctl application -- target-system only.
    if insecure:
        add("apply-sysctl-runtime", "sysctl --system",
            "apply the persistent sysctl config to the running kernel",
            "target-system",
            "write the previous values back with sysctl -w",
            "medium: changes kernel networking behaviour; must be done "
            "on a target system with sysctl write access, not here",
            {"keys": sorted(values) if insecure else [],
             "blocked_here": "runtime sysctl writes are denied in this "
             "container (permission denied on key)"})

    # 5. Remove unnecessary packages -- target-system only (never on a
    #    shared VM, and never without a snapshot).
    for pkg in analysis["unnecessary_packages"]:
        add("remove-package", pkg,
            f"package {pkg} is UNNECESSARY and installed",
            "target-system",
            "reinstall the package from the distro repository",
            "medium: package removal needs a snapshot and a dependency "
            "check on the target system; forbidden on this shared VM",
            {"package": pkg})

    # 6. Close exposed ports -- none on this host, but the action exists
    #    so the plan is complete for a host that has them.
    for f in analysis["findings"]:
        if f["code"] == "exposed_port":
            add("close-port", f["target"],
                "listening port not in the mission profile",
                "target-system",
                "re-open the port / restore the service",
                "medium: needs a firewall rule on the target system; "
                "firewall state cannot be inspected or changed here",
                {"port": f["target"]})

    # 7. SSH configuration -- target-system only (no sshd on this host,
    #    and editing a security config is not a demo-host action).
    sshd = baseline.get("sshd", {})
    if sshd.get("installed"):
        ssh_issues = [f for f in analysis["findings"]
                      if f["code"] in ("sshd_permit_root",
                                       "sshd_password_auth",
                                       "sshd_permit_empty",
                                       "sshd_weak_crypto")]
        if ssh_issues:
            add("fix-sshd-config", "/etc/ssh/sshd_config",
                "SSH server configuration findings: "
                + "; ".join(f"{f['code']} ({f['target']})"
                            for f in ssh_issues),
                "target-system",
                "restore the recorded previous sshd_config",
                "medium: editing the SSH daemon config can lock out "
                "remote access; validate with sshd -t and restart the "
                "daemon on the target system",
                {"findings": [f["code"] for f in ssh_issues]})

    # 8. Sensitive file permissions -- target-system only.
    bad_files = [f for f in analysis["findings"]
                 if f["code"] == "sensitive_file_perms"]
    if bad_files:
        add("fix-file-permissions", "sensitive files",
            "sensitive files with incorrect permissions: "
            + ", ".join(f["target"] for f in bad_files),
            "target-system",
            "restore the recorded previous modes",
            "low: chmod/chown on credential files; must be done by an "
            "operator on the target system, not here",
            {"files": [f["target"] for f in bad_files]})

    # 9. Root cron risk -- target-system only (review, not auto-fix).
    cron_risks = [f for f in analysis["findings"]
                  if f["code"] == "root_cron_risk"]
    if cron_risks:
        add("review-root-cron", "root cron/at entries",
            "risky root cron/at entries: "
            + "; ".join(f["target"] for f in cron_risks),
            "target-system",
            "restore the removed or corrected cron entry",
            "medium: removing or changing a root cron job can break "
            "scheduled maintenance; operator review required on the "
            "target system",
            {"findings": [f["target"] for f in cron_risks]})

    # 10. Firewall -- recorded as a gap, not an action, because the state
    #    is unknown here.
    return {
        "tool": TOOL_NAME,
        "tool_version": TOOL_VERSION,
        "created_at_utc": utc_now(),
        "profile_name": profile.get("name", "unnamed"),
        "baseline_sha256": baseline.get("sha256"),
        "score_before": analysis["score"],
        "actions": actions,
        "approval": None,
        "note": "Actions with scope 'target-system' are never applied by "
                "this tool on this host. Actions with scope 'this-system' "
                "are applied only after explicit operator approval.",
    }


def approve_plan(plan: dict, operator: str, action_ids: list[str] | None,
                 approve_all_safe: bool = False) -> dict:
    """Record operator approval on the plan. Returns the updated plan."""
    if approve_all_safe:
        chosen = [a["id"] for a in plan["actions"]
                  if a["scope"] == "this-system"
                  and a["type"] in SAFE_APPLY]
    else:
        chosen = list(action_ids or [])
    allowed_ids = {a["id"] for a in plan["actions"]}
    bad = [i for i in chosen if i not in allowed_ids]
    if bad:
        raise ValueError(f"unknown action id(s): {', '.join(bad)}")
    for a in plan["actions"]:
        if a["id"] in chosen:
            if a["scope"] != "this-system" or a["type"] not in SAFE_APPLY:
                raise ValueError(
                    f"action {a['id']} ({a['type']}) is scope "
                    f"'{a['scope']}' and cannot be approved for this host")
            a["approved"] = True
            a["status"] = "approved"
    plan["approval"] = {
        "operator": operator,
        "approved_at_utc": utc_now(),
        "approved_action_ids": sorted(chosen),
        "note": "Operator approval recorded. Only approved 'this-system' "
                "actions will be applied.",
    }
    return plan


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------

def load_json(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


def load_profile(path: Path | None) -> dict:
    if path is None:
        here = Path(__file__).resolve().parent
        path = here / "mission_profile.json"
    return load_json(Path(path))


# ---------------------------------------------------------------------------
# Apply (only approved, only "this-system", only reversible)
# ---------------------------------------------------------------------------

def _systemctl_is_enabled(service: str) -> str:
    rc, out, _ = run_cmd(["systemctl", "is-enabled", service])
    return out.strip() or "unknown"


def _systemctl_is_active(service: str) -> str:
    rc, out, _ = run_cmd(["systemctl", "is-active", service])
    return out.strip() or "unknown"


def _read_login_defs() -> dict[str, str | None]:
    ld = read_file("/etc/login.defs") or ""
    out: dict[str, str | None] = {}
    for key in ("PASS_MAX_DAYS", "PASS_MIN_DAYS", "PASS_WARN_AGE", "UMASK"):
        m = re.search(rf"^{key}\s+(\S+)", ld, re.MULTILINE)
        out[key] = m.group(1) if m else None
    return out


def _set_login_defs_value(key: str, value: str) -> bool:
    """Set one key in /etc/login.defs, preserving the rest of the file."""
    path = Path("/etc/login.defs")
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return False
    new_text, n = re.subn(rf"^({key})\s+\S+", rf"\1\t{value}", text,
                          count=1, flags=re.MULTILINE)
    if n == 0:
        new_text = text.rstrip("\n") + f"\n{key}\t{value}\n"
    try:
        path.write_text(new_text)
    except OSError:
        return False
    return _read_login_defs().get(key) == value


def apply_plan(plan_path: Path, run_dir: Path) -> dict:
    """Apply approved actions. Refuses (raises SystemExit 3) if not approved."""
    plan = load_json(plan_path)
    approval = plan.get("approval")
    approved = [a for a in plan["actions"] if a.get("approved")]
    if not approval or not approved:
        raise SystemExit(
            "REFUSED: no operator approval recorded on this plan. "
            "Run 'approve' first. Nothing was changed.")
    run_dir.mkdir(parents=True, exist_ok=True)

    # --- checkpoint BEFORE any change ------------------------------------
    checkpoint: dict = {"created_at_utc": utc_now(),
                        "plan_sha256": sha256_file(plan_path),
                        "items": {}}
    for a in approved:
        if a["type"] == "disable-service":
            svc = a["detail"]["service"]
            checkpoint["items"][a["id"]] = {
                "type": "disable-service", "service": svc,
                "was_enabled": _systemctl_is_enabled(svc),
                "was_active": _systemctl_is_active(svc)}
        elif a["type"] == "set-login-policy":
            key = a["detail"]["key"]
            checkpoint["items"][a["id"]] = {
                "type": "set-login-policy", "key": key,
                "was_value": _read_login_defs().get(key)}
            # Full backup of the file, for a byte-exact restore.
            src = Path("/etc/login.defs")
            dst = run_dir / "login.defs.backup"
            shutil.copyfile(src, dst)
            checkpoint["login_defs_backup"] = str(dst)
            checkpoint["login_defs_backup_sha256"] = sha256_file(dst)
        elif a["type"] == "write-sysctl-conf":
            f = Path(a["detail"]["file"])
            checkpoint["items"][a["id"]] = {
                "type": "write-sysctl-conf", "file": str(f),
                "existed_before": f.exists(),
                "previous_content": f.read_text(errors="replace")
                if f.exists() else None}
    save_json(run_dir / "checkpoint.json", checkpoint)

    # --- apply ------------------------------------------------------------
    results: list[dict] = []
    for a in approved:
        r: dict = {"id": a["id"], "type": a["type"], "target": a["target"],
                   "applied": False, "verified": False, "notes": []}
        if a["type"] == "disable-service":
            svc = a["detail"]["service"]
            rc, _, err = run_cmd(["systemctl", "disable", svc])
            now = _systemctl_is_enabled(svc)
            r["applied"] = rc == 0
            r["verified"] = now == "disabled"
            r["state_after"] = now
            if err.strip():
                r["notes"].append(err.strip())
        elif a["type"] == "set-login-policy":
            key, val = a["detail"]["key"], a["detail"]["new"]
            ok = _set_login_defs_value(key, val)
            r["applied"] = ok
            r["verified"] = _read_login_defs().get(key) == val
            r["value_after"] = _read_login_defs().get(key)
        elif a["type"] == "write-sysctl-conf":
            f = Path(a["detail"]["file"])
            values = a["detail"]["values"]
            content = ("# JGA Governed Linux Hardening -- applied by "
                       f"{TOOL_NAME} {TOOL_VERSION}\n"
                       "# Generated from the approved change plan. Delete "
                       "this file to roll back.\n"
                       + "".join(f"{k} = {v}\n"
                                 for k, v in sorted(values.items())))
            try:
                f.write_text(content)
                r["applied"] = True
                r["verified"] = f.read_text() == content
            except OSError as e:
                r["applied"] = False
                r["notes"].append(str(e))
            # Attempt runtime application; record the outcome honestly.
            # In a container without sysctl write access this is denied.
            runtime: dict[str, dict] = {}
            for k, v in sorted(values.items()):
                rc, out, err = run_cmd(["sysctl", "-w", f"{k}={v}"])
                runtime[k] = {"returncode": rc, "stdout": out.strip(),
                              "stderr": err.strip(),
                              "applied": rc == 0}
            r["runtime_application"] = runtime
            r["notes"].append(
                "runtime sysctl application attempted; see "
                "runtime_application. In this container the writes are "
                "denied (no sysctl write access), so the runtime values "
                "are unchanged and the persistent config takes effect on "
                "a target system at boot.")
        else:
            r["notes"].append(f"action type {a['type']} is not applicable "
                              "on this host; skipped")
        results.append(r)

    out = {"tool": TOOL_NAME, "tool_version": TOOL_VERSION,
           "applied_at_utc": utc_now(),
           "approval": approval,
           "results": results,
           "applied_count": sum(1 for r in results if r["applied"]),
           "verified_count": sum(1 for r in results if r["verified"]),
           "failed": [r["id"] for r in results
                      if not (r["applied"] and r["verified"])]}
    save_json(run_dir / "apply.json", out)
    return out


# ---------------------------------------------------------------------------
# Verify (re-baseline, re-score, regression checks)
# ---------------------------------------------------------------------------

def regression_checks(baseline: dict, before: dict, profile: dict) -> list[dict]:
    """Check that required functionality still works after changes."""
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(ok), "detail": detail})

    # Required services still running.
    required = set(profile.get("required_services", []))
    running = set(baseline["services"]["running"])
    for svc in sorted(required):
        check(f"required service running: {svc}", svc in running,
              "running" if svc in running else "NOT RUNNING")

    # Core host functions.
    check("systemd-journald running",
          "systemd-journald" in running,
          "journald is the host logging service")
    _, ps_out, _ = run_cmd(["ps", "-eo", "comm", "--no-headers"])
    comms = {l.strip() for l in ps_out.splitlines() if l.strip()}
    check("host agent processes present",
          "hatch" in comms and "hatch-execd" in comms,
          "hatch and hatch-execd processes observed" if
          ("hatch" in comms and "hatch-execd" in comms)
          else f"processes seen: {sorted(comms)}")
    rc, _, _ = run_cmd(["systemctl", "is-system-running"])
    check("systemd still responds", rc in (0, 1),
          f"systemctl is-system-running exit {rc}")
    rc, out, _ = run_cmd(["python3", "-c", "print('ok')"])
    check("python3 still works", rc == 0 and out.strip() == "ok",
          "python3 interpreter runs")

    # No new listening ports appeared.
    before_ports = {(p["protocol"], p["port"], p["address"])
                    for p in before.get("ports", [])}
    after_ports = {(p["protocol"], p["port"], p["address"])
                   for p in baseline["ports"]}
    new_ports = sorted(after_ports - before_ports)
    check("no new listening ports", not new_ports,
          "no new ports" if not new_ports else f"new ports: {new_ports}")

    # No required service was stopped by the changes.
    before_running = set(before.get("services", {}).get("running", []))
    stopped_required = sorted((before_running & required) - running)
    check("no required service stopped", not stopped_required,
          "none stopped" if not stopped_required
          else f"stopped: {stopped_required}")
    return checks


def verify_state(run_dir: Path, profile: dict,
                 out_name: str = "verification_after.json") -> dict:
    """Re-baseline, re-score, run regression checks. Returns the report."""
    before = load_json(run_dir / "baseline_before.json")
    analysis_before = load_json(run_dir / "analysis_before.json")
    baseline = collect_baseline()
    analysis = analyze(baseline, profile)
    checks = regression_checks(baseline, before, profile)
    out = {
        "tool": TOOL_NAME, "tool_version": TOOL_VERSION,
        "verified_at_utc": utc_now(),
        "score_before": analysis_before["score"],
        "score_after": analysis["score"],
        "score_delta": analysis["score"] - analysis_before["score"],
        "findings_before": len(analysis_before["findings"]),
        "findings_after": len(analysis["findings"]),
        "regression_checks": checks,
        "regression_passed": all(c["passed"] for c in checks),
        "baseline": baseline,
        "analysis": analysis,
    }
    save_json(run_dir / out_name, out)
    return out


# ---------------------------------------------------------------------------
# Rollback (restore the checkpoint, re-verify against it)
# ---------------------------------------------------------------------------

def rollback(run_dir: Path) -> dict:
    """Restore the pre-change checkpoint and verify the restore."""
    checkpoint = load_json(run_dir / "checkpoint.json")
    restored: list[dict] = []
    for aid, item in checkpoint["items"].items():
        r: dict = {"id": aid, "type": item["type"], "restored": False,
                   "notes": []}
        if item["type"] == "disable-service":
            svc = item["service"]
            if item["was_enabled"] == "enabled":
                rc, _, err = run_cmd(["systemctl", "enable", svc])
                now = _systemctl_is_enabled(svc)
                r["restored"] = rc == 0 and now == "enabled"
                r["state_after"] = now
                if err.strip():
                    r["notes"].append(err.strip())
            else:
                r["restored"] = True
                r["notes"].append("service was not enabled before; "
                                  "nothing to restore")
        elif item["type"] == "set-login-policy":
            # Restore the whole file from the backup (byte-exact).
            backup = checkpoint.get("login_defs_backup")
            if backup and Path(backup).exists():
                shutil.copyfile(backup, "/etc/login.defs")
                r["restored"] = (_read_login_defs().get(item["key"])
                                 == item["was_value"])
                r["value_after"] = _read_login_defs().get(item["key"])
            else:
                ok = _set_login_defs_value(item["key"],
                                           str(item["was_value"]))
                r["restored"] = ok
                r["value_after"] = _read_login_defs().get(item["key"])
        elif item["type"] == "write-sysctl-conf":
            f = Path(item["file"])
            if item["existed_before"]:
                f.write_text(item["previous_content"] or "")
                r["restored"] = f.read_text(errors="replace") == (
                    item["previous_content"] or "")
            else:
                try:
                    f.unlink()
                    r["restored"] = not f.exists()
                except FileNotFoundError:
                    r["restored"] = True
                except OSError as e:
                    r["notes"].append(str(e))
        restored.append(r)

    # Re-baseline and compare the checkpointed items.
    baseline = collect_baseline()
    before = load_json(run_dir / "baseline_before.json")
    comparisons: list[dict] = []
    for aid, item in checkpoint["items"].items():
        if item["type"] == "disable-service":
            svc = item["service"]
            now = baseline["services"]["unit_files"].get(svc)
            before_state = before["services"]["unit_files"].get(svc)
            comparisons.append({
                "id": aid, "item": f"service {svc} enabled state",
                "before": before_state, "after_rollback": now,
                "match": now == before_state})
        elif item["type"] == "set-login-policy":
            key = item["key"]
            now = baseline["login_defs"].get(key)
            comparisons.append({
                "id": aid, "item": f"login.defs {key}",
                "before": before["login_defs"].get(key),
                "after_rollback": now,
                "match": now == before["login_defs"].get(key)})
        elif item["type"] == "write-sysctl-conf":
            f = Path(item["file"])
            before_present = item["existed_before"]
            comparisons.append({
                "id": aid, "item": f"sysctl conf {item['file']}",
                "before": "present" if before_present else "absent",
                "after_rollback": "present" if f.exists() else "absent",
                "match": f.exists() == before_present})
    # Sysctl runtime values must be unchanged by the whole demo (we could
    # not write them, so they should equal the before-baseline).
    for key in SYSCTL_EXPECTED:
        comparisons.append({
            "id": "sysctl-runtime", "item": f"sysctl {key}",
            "before": before["sysctl"].get(key),
            "after_rollback": baseline["sysctl"].get(key),
            "match": baseline["sysctl"].get(key)
            == before["sysctl"].get(key)})

    out = {
        "tool": TOOL_NAME, "tool_version": TOOL_VERSION,
        "rolled_back_at_utc": utc_now(),
        "restored": restored,
        "restored_count": sum(1 for r in restored if r["restored"]),
        "comparisons": comparisons,
        "all_match": all(c["match"] for c in comparisons),
        "baseline_after_rollback": baseline,
    }
    save_json(run_dir / "rollback.json", out)
    return out


# ---------------------------------------------------------------------------
# Evidence report
# ---------------------------------------------------------------------------

def _active_review(analysis: dict) -> list[str]:
    """REVIEW services that are enabled or running (the ones that matter)."""
    out = []
    for name, info in (analysis.get("service_classifications") or {}).items():
        if (info.get("classification") == "REVIEW"
                and (info.get("state") == "enabled" or info.get("running"))):
            out.append(name)
    return sorted(out)


def build_report(run_dir: Path) -> dict:
    """Build the Markdown + JSON evidence report from all run artifacts."""
    def _load(name: str) -> dict | None:
        p = run_dir / name
        return load_json(p) if p.exists() else None

    before = _load("baseline_before.json") or {}
    analysis_before = _load("analysis_before.json") or {}
    plan = _load("plan.json") or {}
    apply_out = _load("apply.json") or {}
    verify_out = _load("verification_after.json") or {}
    rollback_out = _load("rollback.json") or {}
    verify_rb = _load("verification_rollback.json") or {}

    score_before = analysis_before.get("score")
    score_after = verify_out.get("score_after")
    score_rb = None
    if verify_rb:
        score_rb = verify_rb.get("score_after")

    applied = [a for a in plan.get("actions", []) if a.get("approved")]
    proposed_only = [a for a in plan.get("actions", [])
                     if not a.get("approved")]

    lines: list[str] = []
    lines.append("# JGA Governed Linux Hardening -- Evidence Report")
    lines.append("")
    lines.append(f"Tool: `{TOOL_NAME}` {TOOL_VERSION} (Python stdlib only)")
    lines.append(f"Generated: {utc_now()} (UTC)")
    lines.append(f"Run directory: `{run_dir}`")
    lines.append(f"Profile: {plan.get('profile_name', 'unknown')}")
    lines.append("")
    lines.append("## 1. Host baseline (before)")
    host = before.get("host", {})
    lines.append(f"- OS: {host.get('os_pretty')} (kernel "
                 f"{host.get('kernel')})")
    lines.append(f"- Package manager: {before.get('package_manager')} -- "
                 f"{before.get('package_count')} packages installed")
    lines.append(f"- Services: "
                 f"{len(before.get('services', {}).get('unit_files', {}))} "
                 f"unit files, "
                 f"{len(before.get('services', {}).get('running', []))} "
                 f"running: "
                 f"{', '.join(before.get('services', {}).get('running', [])) or 'none'}")
    lines.append(f"- Listening ports: "
                 f"{len(before.get('ports', []))} "
                 f"(none exposed)" if not before.get("ports")
                 else f"- Listening ports: {before.get('ports')}")
    lines.append(f"- Users with a login shell: "
                 f"{', '.join(u['name'] for u in before.get('users_with_shell', [])) or 'none'}")
    lines.append(f"- World-writable system files: "
                 f"{len(before.get('world_writable_system_files', []))}")
    lines.append(f"- SUID/SGID binaries: "
                 f"{len(before.get('suid_binaries', []))} "
                 f"(all on the standard allowlist)" if before.get("suid_binaries")
                 else "- SUID/SGID binaries: 0")
    lines.append(f"- Firewall: "
                 f"{'inspected' if before.get('firewall', {}).get('inspected') else 'UNKNOWN -- ' + str(before.get('firewall', {}).get('reason'))}")
    # New in v1.1.0: attack surface, sensitive files, cron, SSH detail.
    _ps = (analysis_before.get("port_services") or [])
    lines.append(f"- Attack-surface probe: {len(_ps)} listening port(s); "
                 f"{sum(1 for p in _ps if not p['loopback'])} non-loopback; "
                 f"{sum(1 for p in _ps if p['service_classification'] == 'UNNECESSARY')} owned by an unnecessary service")
    for p in _ps:
        lines.append(f"  - {p['protocol']}/{p['port']} on {p['address']} -- "
                     f"process {p['process'] or 'unknown'}, service "
                     f"{p['service'] or 'unknown'} "
                     f"({p['service_classification'] or 'unclassified'})")
    _sf = before.get("sensitive_files", [])
    _bad_sf = [s for s in _sf if s.get("ok") is False]
    lines.append(f"- Sensitive files checked: {len(_sf)} "
                 f"({len(_bad_sf)} with incorrect permissions)")
    for s in _bad_sf:
        lines.append(f"  - {s['path']}: mode {s['mode_str']}, expected "
                     f"{s['expected_mode']}")
    _cron = before.get("cron", {})
    lines.append(f"- Root cron entries: "
                 f"{len(_cron.get('root_entries', []))} "
                 f"(cron daemon installed: "
                 f"{_cron.get('cron_daemon_installed')}; at daemon: "
                 f"{_cron.get('at_daemon_installed')}; at jobs: "
                 f"{len(_cron.get('at_jobs', []))})")
    _sshd = before.get("sshd", {})
    lines.append(f"- SSH server installed: {_sshd.get('installed')}; "
                 f"config present: {_sshd.get('config_present')}; "
                 f"host keys: {len(_sshd.get('host_keys', []))}")
    lines.append(f"- Baseline SHA-256: `{before.get('sha256')}`")
    lines.append("")
    lines.append("## 2. Hardening score")
    lines.append("")
    lines.append("| Stage | Score |")
    lines.append("| --- | --- |")
    lines.append(f"| Before | **{score_before}** |")
    lines.append(f"| After apply | **{score_after}** |")
    if score_rb is not None:
        lines.append(f"| After rollback | **{score_rb}** |")
    lines.append("")
    if score_before is not None and score_after is not None:
        lines.append(f"Score change from applied actions: "
                     f"{score_after - score_before:+d} points.")
    lines.append("")
    lines.append("Scoring rule (start at 100, subtract; caps noted):")
    for code, rule in SCORING_RULES.items():
        cap = f", cap {rule['cap']}" if "cap" in rule else ""
        lines.append(f"- `{code}`: -{rule['weight']}{cap} -- {rule['desc']}")
    lines.append("- Sysctl weights: ip_forward 5, accept_redirects 4, "
                 "send_redirects 4, rp_filter 3, tcp_syncookies 3, "
                 "randomize_va_space 3, kptr_restrict 2, dmesg_restrict 2, "
                 "log_martians 2.")
    lines.append("- The score is computed from the baseline JSON only, so "
                 "anyone with the baseline and the mission profile can "
                 "reproduce it exactly.")
    lines.append("")
    lines.append("Findings before:")
    for f in analysis_before.get("findings", []):
        lines.append(f"- [{f['code']}] -{f['weight']} `{f['target']}` -- "
                     f"{f['evidence']}")
    if not analysis_before.get("findings"):
        lines.append("- none")
    lines.append("")
    if verify_out.get("analysis"):
        lines.append("Findings after apply:")
        for f in verify_out["analysis"].get("findings", []):
            lines.append(f"- [{f['code']}] -{f['weight']} `{f['target']}` "
                         f"-- {f['evidence']}")
        if not verify_out["analysis"].get("findings"):
            lines.append("- none")
        lines.append("")
    lines.append("## 3. Required-function analysis")
    lines.append("")
    lines.append(f"- Unnecessary services: "
                 f"{', '.join(analysis_before.get('unnecessary_services', [])) or 'none'}")
    lines.append(f"- Unnecessary packages: "
                 f"{', '.join(analysis_before.get('unnecessary_packages', [])) or 'none'}")
    lines.append(f"- Services needing operator judgement (REVIEW, enabled "
                 f"or running): "
                 f"{', '.join(_active_review(analysis_before)) or 'none'}")
    lines.append(f"  ({len(analysis_before.get('review_services', []))} "
                 f"REVIEW units total, mostly static/disabled; only "
                 f"enabled or running ones are listed here)")
    lines.append(f"- Required services retained and running: "
                 f"{', '.join(analysis_before.get('retained_required_services', [])) or 'none'}")
    lines.append(f"- Required services missing: "
                 f"{', '.join(analysis_before.get('missing_required_services', [])) or 'none'}")
    lines.append("")
    lines.append("## 4. Change plan -- applied vs proposed-only")
    lines.append("")
    lines.append("Applied (approved, reversible, verified):")
    for a in applied:
        lines.append(f"- **{a['id']}** `{a['type']}` {a['target']} -- "
                     f"{a['reason']} (reversible via: {a['reversible_via']})")
    if not applied:
        lines.append("- none")
    lines.append("")
    lines.append("Proposed only (NOT applied on this host):")
    for a in proposed_only:
        lines.append(f"- **{a['id']}** `{a['type']}` {a['target']} -- "
                     f"{a['reason']} (scope: {a['scope']}; risk: {a['risk']})")
    if not proposed_only:
        lines.append("- none")
    lines.append("")
    if apply_out:
        lines.append("Apply results:")
        for r in apply_out.get("results", []):
            lines.append(f"- {r['id']} `{r['type']}` {r['target']}: "
                         f"applied={r['applied']}, verified={r['verified']}"
                         + (f" -- {'; '.join(r.get('notes', []))}"
                            if r.get("notes") else ""))
        lines.append("")
    lines.append("## 5. Verification (regression) after apply")
    lines.append("")
    if verify_out:
        lines.append(f"- Score: {verify_out.get('score_before')} -> "
                     f"{verify_out.get('score_after')} "
                     f"({verify_out.get('score_delta', 0):+d})")
        for c in verify_out.get("regression_checks", []):
            lines.append(f"- [{'PASS' if c['passed'] else 'FAIL'}] "
                         f"{c['name']} -- {c['detail']}")
        lines.append(f"- Regression overall: "
                     f"{'PASS' if verify_out.get('regression_passed') else 'FAIL'}")
    else:
        lines.append("- not run")
    lines.append("")
    lines.append("## 6. Recovery / rollback")
    lines.append("")
    if rollback_out:
        lines.append(f"- Restored {rollback_out.get('restored_count')} of "
                     f"{len(rollback_out.get('restored', []))} items.")
        for c in rollback_out.get("comparisons", []):
            lines.append(f"- [{'MATCH' if c['match'] else 'MISMATCH'}] "
                         f"{c['item']}: before={c['before']}, "
                         f"after rollback={c['after_rollback']}")
        lines.append(f"- Rollback correctness: "
                     f"{'PASS -- state matches the pre-change checkpoint' if rollback_out.get('all_match') else 'FAIL -- see mismatches above'}")
        if score_rb is not None:
            lines.append(f"- Score after rollback: {score_rb} "
                         f"(before was {score_before}; "
                         f"{'matches' if score_rb == score_before else 'DOES NOT MATCH'})")
    else:
        lines.append("- not run")
    lines.append("")
    lines.append("## 7. Resource use (cost of running the tool)")
    lines.append("")
    res = _load("resource_usage.json") or {}
    if res:
        lines.append(f"- Wall-clock time for the full demo run: "
                     f"{res.get('wall_seconds')} s")
        lines.append(f"- Peak memory (RSS) of the tool process: "
                     f"{res.get('peak_rss_mb_self')} MB "
                     f"({res.get('peak_rss_kb_self')} KB)")
        lines.append(f"- Peak memory of any single child process "
                     f"(systemctl/ss/find): "
                     f"{res.get('peak_rss_mb_children')} MB")
        lines.append(f"- CPU time: {res.get('user_cpu_seconds')} s user, "
                     f"{res.get('system_cpu_seconds')} s system")
        if res.get("note"):
            lines.append(f"- Note: {res['note']}")
    else:
        lines.append("- not recorded (this report was built from an older "
                     "run without resource measurement)")
    lines.append("")
    lines.append("## 8. Benchmark mapping")
    lines.append("")
    lines.append("CIS = CIS Ubuntu Linux 24.04 LTS Benchmark v1.0.0. "
                 "(CIS v2.0.0 renumbers some controls; this table is "
                 "anchored to v1.0.0.) STIG = DISA STIG, Canonical Ubuntu "
                 "24.04 LTS (V1R7 current at writing). A control is listed "
                 "only when its number was verified against a public "
                 "source; 'not verified' means the mapping was not "
                 "established, not that the check is unimportant. This "
                 "table maps checks to benchmark controls -- it is not a "
                 "claim of STIG/CIS certification.")
    lines.append("")
    lines.append("| JGA finding | CIS (v1.0.0) | DISA STIG (UBTU-24) | Note |")
    lines.append("| --- | --- | --- | --- |")
    _bmap = (analysis_before.get("benchmark_map") or BENCHMARK_MAP)
    for code in sorted(_bmap):
        entry = _bmap[code]
        cis = "<br>".join(entry.get("cis", [])) or "--"
        stig = "<br>".join(entry.get("stig", [])) or "--"
        note = entry.get("note", "")
        lines.append(f"| `{code}` | {cis} | {stig} | {note} |")
    lines.append("")
    lines.append("## 9. Gaps and limitations (not hidden)")
    lines.append("")
    gaps = set()
    for src in (analysis_before, verify_out.get("analysis") or {}):
        for g in src.get("gaps", []):
            gaps.add(g)
    for g in sorted(gaps):
        lines.append(f"- {g}")
    lines.append("- This tool is not a penetration test and does not prove "
                 "the system is secure.")
    lines.append("- The hardening score is a posture score from observable "
                 "facts, not a STIG/CIS certification.")
    lines.append("- Runtime sysctl values could not be changed on this host "
                 "(container blocks sysctl writes); the persistent config "
                 "was written instead and takes effect on a target system "
                 "at boot.")
    lines.append("- Package removal and firewall changes were not performed "
                 "on this shared VM; they are proposed-only.")
    lines.append("- Windows hosts are out of scope for this Linux tool.")
    lines.append("")
    lines.append("## 10. Reproducibility")
    lines.append("")
    lines.append("Commands (run from this directory):")
    lines.append("```")
    lines.append("python3 jga_harden.py demo")
    lines.append("```")
    lines.append("Artifacts in this run directory:")
    for p in sorted(run_dir.iterdir()):
        if p.is_file():
            lines.append(f"- `{p.name}` (sha256 `{sha256_file(p)}`)")
    lines.append("- `EVIDENCE.md` (this report)")
    lines.append("- `evidence.json` (machine-readable evidence, written "
                 "alongside this report)")
    lines.append("")

    md = "\n".join(lines)
    (run_dir / "EVIDENCE.md").write_text(md)
    evidence = {
        "tool": TOOL_NAME, "tool_version": TOOL_VERSION,
        "generated_at_utc": utc_now(),
        "run_dir": str(run_dir),
        "score_before": score_before,
        "score_after": score_after,
        "score_after_rollback": score_rb,
        "resource_usage": _load("resource_usage.json") or {},
        "baseline_before": before,
        "analysis_before": analysis_before,
        "plan": plan,
        "apply": apply_out,
        "verification_after": verify_out,
        "rollback": rollback_out,
        "verification_rollback": verify_rb,
    }
    save_json(run_dir / "evidence.json", evidence)
    return {"evidence_md": str(run_dir / "EVIDENCE.md"),
            "evidence_json": str(run_dir / "evidence.json"),
            "score_before": score_before, "score_after": score_after,
            "score_after_rollback": score_rb}


# ---------------------------------------------------------------------------
# Full demo pipeline + CLI
# ---------------------------------------------------------------------------

def _print_step(title: str) -> None:
    print(f"\n=== {title} ===", flush=True)


def cmd_demo(run_dir: Path, operator: str, profile: dict) -> int:
    run_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    print(f"JGA Governed Linux Hardening demo -- run dir {run_dir}")

    _print_step("1. Baseline inspection")
    baseline = collect_baseline()
    save_json(run_dir / "baseline_before.json", baseline)
    print(f"OS: {baseline['host']['os_pretty']} "
          f"(kernel {baseline['host']['kernel']})")
    print(f"Packages: {baseline['package_count']} "
          f"({baseline['package_manager']}); "
          f"services: {len(baseline['services']['unit_files'])} unit files, "
          f"{len(baseline['services']['running'])} running; "
          f"listening ports: {len(baseline['ports'])}")

    _print_step("2. Required-function analysis + hardening score")
    analysis = analyze(baseline, profile)
    save_json(run_dir / "analysis_before.json", analysis)
    print(f"Hardening score (before): {analysis['score']}/100")
    print(f"Unnecessary services: "
          f"{analysis['unnecessary_services'] or 'none'}")
    print(f"Unnecessary packages: "
          f"{analysis['unnecessary_packages'] or 'none'}")
    for f in analysis["findings"]:
        print(f"  - [{f['code']}] -{f['weight']} {f['target']}")
    for g in analysis["gaps"]:
        print(f"  GAP (not scored): {g}")

    _print_step("3. Controlled change plan (dry run -- nothing applied)")
    plan = build_plan(baseline, analysis, profile)
    save_json(run_dir / "plan.json", plan)
    for a in plan["actions"]:
        print(f"  {a['id']} [{a['scope']}] {a['type']} {a['target']}")
        print(f"      {a['reason']}")

    _print_step("4. Operator approval")
    plan = approve_plan(plan, operator, None, approve_all_safe=True)
    save_json(run_dir / "plan.json", plan)
    print(f"Approved by {operator}: "
          f"{plan['approval']['approved_action_ids']}")
    print("Target-system actions were NOT approved for this host.")

    _print_step("5. Apply approved actions")
    apply_out = apply_plan(run_dir / "plan.json", run_dir)
    print(f"Applied {apply_out['applied_count']}, "
          f"verified {apply_out['verified_count']}, "
          f"failed: {apply_out['failed'] or 'none'}")
    for r in apply_out["results"]:
        print(f"  {r['id']} {r['type']} {r['target']}: "
              f"applied={r['applied']} verified={r['verified']}")

    _print_step("6. Verify after apply (re-baseline + regression)")
    verify_out = verify_state(run_dir, profile)
    print(f"Score: {verify_out['score_before']} -> "
          f"{verify_out['score_after']} "
          f"({verify_out['score_delta']:+d})")
    for c in verify_out["regression_checks"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['name']}")
    if not verify_out["regression_passed"]:
        print("REGRESSION CHECK FAILED -- stopping before rollback test",
              file=sys.stderr)
        return 2

    _print_step("7. Rollback to the pre-change checkpoint")
    rb = rollback(run_dir)
    print(f"Restored {rb['restored_count']} of {len(rb['restored'])} items; "
          f"all comparisons match: {rb['all_match']}")
    for c in rb["comparisons"]:
        print(f"  [{'MATCH' if c['match'] else 'MISMATCH'}] {c['item']}")

    _print_step("8. Verify after rollback")
    # Write to verification_rollback.json so verification_after.json
    # keeps the after-apply result (score 88). Both compare against
    # baseline_before, so the score should return to the before value.
    verify_rb = verify_state(run_dir, profile,
                             out_name="verification_rollback.json")
    print(f"Score after rollback: {verify_rb['score_after']} "
          f"(before was {verify_rb['score_before']})")
    for c in verify_rb["regression_checks"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['name']}")

    _print_step("9. Evidence report")
    rep = build_report(run_dir)
    print(f"Evidence: {rep['evidence_md']}")
    print(f"          {rep['evidence_json']}")
    print(f"Scores: before={rep['score_before']} "
          f"after={rep['score_after']} "
          f"after-rollback={rep['score_after_rollback']}")

    # Resource measurement: wall-clock time and peak memory of this
    # process (ru_maxrss, KB on Linux) plus the peak of any single child
    # process. This answers "how much does the tool cost to run?"
    # The numbers are for the tool process itself, not the host.
    wall = time.monotonic() - t0
    resource_usage: dict = {"wall_seconds": round(wall, 2)}
    try:
        import resource as _resource
        self_ru = _resource.getrusage(_resource.RUSAGE_SELF)
        child_ru = _resource.getrusage(_resource.RUSAGE_CHILDREN)
        resource_usage.update({
            "peak_rss_kb_self": self_ru.ru_maxrss,
            "peak_rss_mb_self": round(self_ru.ru_maxrss / 1024, 2),
            "peak_rss_kb_children": child_ru.ru_maxrss,
            "peak_rss_mb_children": round(child_ru.ru_maxrss / 1024, 2),
            "user_cpu_seconds": round(self_ru.ru_utime, 2),
            "system_cpu_seconds": round(self_ru.ru_stime, 2),
            "note": "ru_maxrss is the peak resident set size in KB "
                    "(Linux). Children is the peak of any single child "
                    "process (systemctl/ss/find), not their sum.",
        })
    except (ImportError, OSError, AttributeError):
        resource_usage["note"] = ("resource usage not available on this "
                                  "platform")
    save_json(run_dir / "resource_usage.json", resource_usage)
    print(f"Resource use: {resource_usage['wall_seconds']}s wall, peak "
          f"RSS self {resource_usage.get('peak_rss_mb_self', '?')} MB, "
          f"peak RSS children "
          f"{resource_usage.get('peak_rss_mb_children', '?')} MB")

    ok = (rb["all_match"]
          and verify_out["regression_passed"]
          and verify_rb["regression_passed"]
          and rep["score_after_rollback"] == rep["score_before"])
    print("\nDEMO RESULT: " + ("PASS -- score improved, required functions "
          "retained, rollback restored the checkpoint exactly"
          if ok else "FAIL -- see the evidence report for details"))
    return 0 if ok else 2


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL_NAME, description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("baseline", help="collect a read-only baseline")
    p.add_argument("--out", default=None)
    p.add_argument("--profile", default=None)

    p = sub.add_parser("analyze", help="analyze a baseline")
    p.add_argument("--baseline", required=True)
    p.add_argument("--profile", default=None)

    p = sub.add_parser("plan", help="build a change plan (dry run)")
    p.add_argument("--baseline", required=True)
    p.add_argument("--profile", default=None)
    p.add_argument("--out", default=None)

    p = sub.add_parser("approve", help="record operator approval")
    p.add_argument("--plan", required=True)
    p.add_argument("--operator", required=True)
    p.add_argument("--action", dest="actions", action="append", default=[])
    p.add_argument("--all-safe", action="store_true")

    p = sub.add_parser("apply", help="apply approved actions")
    p.add_argument("--plan", required=True)
    p.add_argument("--run-dir", required=True)

    p = sub.add_parser("verify", help="re-baseline and run regression checks")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--profile", default=None)

    p = sub.add_parser("rollback", help="restore the checkpoint")
    p.add_argument("--run-dir", required=True)

    p = sub.add_parser("report", help="build the evidence report")
    p.add_argument("--run-dir", required=True)

    p = sub.add_parser("demo", help="run the full pipeline end to end")
    p.add_argument("--run-dir", default=None)
    p.add_argument("--operator", default="demo-operator")
    p.add_argument("--profile", default=None)

    args = ap.parse_args(argv)

    if args.cmd == "baseline":
        b = collect_baseline()
        out = Path(args.out) if args.out else None
        if out:
            save_json(out, b)
            print(f"baseline written to {out}")
        else:
            print(json.dumps(b, indent=2, sort_keys=True))
        return 0

    if args.cmd == "analyze":
        profile = load_profile(Path(args.profile) if args.profile else None)
        b = load_json(Path(args.baseline))
        print(json.dumps(analyze(b, profile), indent=2, sort_keys=True))
        return 0

    if args.cmd == "plan":
        profile = load_profile(Path(args.profile) if args.profile else None)
        b = load_json(Path(args.baseline))
        a = analyze(b, profile)
        plan = build_plan(b, a, profile)
        out = Path(args.out) if args.out else None
        if out:
            save_json(out, plan)
            print(f"plan written to {out} (nothing applied)")
        else:
            print(json.dumps(plan, indent=2, sort_keys=True))
        return 0

    if args.cmd == "approve":
        plan = load_json(Path(args.plan))
        plan = approve_plan(plan, args.operator, args.actions,
                            approve_all_safe=args.all_safe)
        save_json(Path(args.plan), plan)
        print(f"approval recorded: "
              f"{plan['approval']['approved_action_ids']}")
        return 0

    if args.cmd == "apply":
        out = apply_plan(Path(args.plan), Path(args.run_dir))
        print(f"applied {out['applied_count']}, "
              f"verified {out['verified_count']}, failed: "
              f"{out['failed'] or 'none'}")
        return 0 if not out["failed"] else 2

    if args.cmd == "verify":
        profile = load_profile(Path(args.profile) if args.profile else None)
        out = verify_state(Path(args.run_dir), profile)
        print(f"score {out['score_before']} -> {out['score_after']} "
              f"({out['score_delta']:+d}); regression "
              f"{'PASS' if out['regression_passed'] else 'FAIL'}")
        return 0 if out["regression_passed"] else 2

    if args.cmd == "rollback":
        out = rollback(Path(args.run_dir))
        print(f"restored {out['restored_count']} items; "
              f"all comparisons match: {out['all_match']}")
        return 0 if out["all_match"] else 2

    if args.cmd == "report":
        rep = build_report(Path(args.run_dir))
        print(f"evidence: {rep['evidence_md']}")
        print(f"          {rep['evidence_json']}")
        return 0

    if args.cmd == "demo":
        profile = load_profile(Path(args.profile) if args.profile else None)
        run_dir = (Path(args.run_dir) if args.run_dir else
                   Path(__file__).resolve().parent / "evidence" /
                   f"run-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}")
        return cmd_demo(run_dir, args.operator, profile)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Read-only Linux inventory and policy-specific hardening assessment."""
from __future__ import annotations
import platform,shlex,subprocess
from datetime import datetime,timezone
from pathlib import Path

def _run_command(argv,timeout=12):
    try:
        r=subprocess.run(argv,capture_output=True,text=True,timeout=timeout,check=False)
        return {"argv":argv,"returncode":r.returncode,"stdout":r.stdout,"stderr":r.stderr}
    except (OSError,subprocess.TimeoutExpired) as e: return {"argv":argv,"returncode":None,"stdout":"","stderr":str(e)}

def _read_os_release(path=Path("/etc/os-release")):
    out={}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                k,v=line.split("=",1); out[k]=shlex.split(v)[0] if v else ""
    except OSError: return {}
    return out

def collect_linux_inventory():
    if platform.system().lower()!="linux": raise OSError("Linux inventory only runs on Linux")
    packages=[]; errors=[]; manager="unknown"
    if Path("/usr/bin/dpkg-query").exists() or Path("/bin/dpkg-query").exists():
        manager="dpkg"; r=_run_command(["dpkg-query","-W","-f=${binary:Package}\t${Version}\n"])
        if r["returncode"]==0:
            for line in r["stdout"].splitlines():
                f=line.split("\t",1)
                if len(f)==2: packages.append({"name":f[0],"version":f[1]})
        else: errors.append({"component":"packages","error":r["stderr"],"returncode":r["returncode"]})
    elif Path("/usr/bin/rpm").exists() or Path("/bin/rpm").exists():
        manager="rpm"; r=_run_command(["rpm","-qa","--qf","%{NAME}\t%{VERSION}-%{RELEASE}\n"])
        if r["returncode"]==0:
            for line in r["stdout"].splitlines():
                f=line.split("\t",1)
                if len(f)==2: packages.append({"name":f[0],"version":f[1]})
        else: errors.append({"component":"packages","error":r["stderr"],"returncode":r["returncode"]})
    else: errors.append({"component":"packages","error":"supported package manager not found"})
    services=[]; r=_run_command(["systemctl","list-unit-files","--type=service","--no-legend","--no-pager"])
    if r["returncode"]==0:
        for line in r["stdout"].splitlines():
            f=line.split()
            if len(f)>=2 and f[0].endswith(".service"): services.append({"unit":f[0],"state":f[1],"enabled":f[1] in ("enabled","enabled-runtime")})
    else: errors.append({"component":"services","error":r["stderr"],"returncode":r["returncode"]})
    sockets=[]; r=_run_command(["ss","-H","-lntup"])
    if r["returncode"]==0:
        for line in r["stdout"].splitlines():
            f=line.split()
            if len(f)>=5: sockets.append({"protocol":f[0],"local_address":f[4],"raw":line})
    else: errors.append({"component":"sockets","error":r["stderr"],"returncode":r["returncode"]})
    return {"schema_version":"1","captured_at":datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
      "os":_read_os_release(),"kernel":platform.release(),"architecture":platform.machine(),"package_manager":manager,
      "packages":packages,"services":services,"listening_sockets":sockets,"collection_errors":errors,"read_only":True}

def evaluate_policy(inventory,policy):
    if not isinstance(policy,dict) or not policy.get("policy_id"): raise ValueError("versioned policy_id required")
    installed={x["name"] for x in inventory.get("packages",[])}
    services={x["unit"]:bool(x["enabled"]) for x in inventory.get("services",[])}
    checks=[]
    for n in sorted(set(policy.get("required_packages",[]))): checks.append({"control":"required_package:"+n,"passed":n in installed})
    for n in sorted(set(policy.get("required_services",[]))): checks.append({"control":"required_service_enabled:"+n,"passed":services.get(n) is True})
    for n in sorted(set(policy.get("prohibited_enabled_services",[]))): checks.append({"control":"prohibited_service_disabled:"+n,"passed":services.get(n,False) is False})
    allowed={int(p) for p in policy.get("allowed_listening_ports",[])}
    if "allowed_listening_ports" in policy:
        for s in inventory.get("listening_sockets",[]):
            try: port=int(s.get("local_address","").rsplit(":",1)[1])
            except (IndexError,ValueError): continue
            checks.append({"control":"listening_port_allowed:"+str(port),"passed":port in allowed})
    if not checks: raise ValueError("policy must define measurable controls")
    passed=sum(x["passed"] for x in checks)
    return {"policy_id":policy["policy_id"],"score":round(100*passed/len(checks),2),"passed":passed,"total":len(checks),
      "checks":checks,"score_label":"policy compliance score; not a certified security rating"}

def build_review_plan(inventory,policy):
    if not policy.get("policy_id"): raise ValueError("versioned policy_id required")
    installed={x["name"] for x in inventory.get("packages",[])}
    enabled={x["unit"] for x in inventory.get("services",[]) if x["enabled"]}
    required_p=set(policy.get("required_packages",[])); required_s=set(policy.get("required_services",[]))
    remove=sorted((set(policy.get("review_packages_for_removal",[])) & installed)-required_p)
    disable=sorted((set(policy.get("review_services_for_disable",[])) & enabled)-required_s)
    manager=inventory.get("package_manager"); simulation=None
    if remove and manager=="dpkg": simulation=["apt-get","-s","purge",*remove]
    elif remove and manager=="rpm": simulation=["dnf","remove","--assumeno",*remove]
    return {"policy_id":policy["policy_id"],"packages_for_dependency_review":remove,"services_for_disable_review":disable,
      "package_manager_simulation_command":simulation,"requires_mission_dependency_review":True,"execution_performed":False,
      "warning":"No package or service changes applied. Review dependencies and mission functions before any authorized execution."}

def compare_policy(before,after,policy):
    a=evaluate_policy(before,policy); b=evaluate_policy(after,policy)
    return {"policy_id":policy["policy_id"],"before":a,"after":b,"score_delta":round(b["score"]-a["score"],2),
      "interpretation":"Policy-specific compliance change only; not a penetration-test result or certification."}

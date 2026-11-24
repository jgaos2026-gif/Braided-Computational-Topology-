"""Read-only Linux inventory and profile assessment. Never alters the host."""
from __future__ import annotations
import shutil, subprocess
from dataclasses import dataclass

@dataclass(frozen=True)
class Inventory:
    packages: tuple[str,...]
    services: tuple[str,...]
    package_manager: str

def _run(command:list[str],timeout:int=20)->list[str]:
    try: result=subprocess.run(command,check=False,capture_output=True,text=True,timeout=timeout)
    except (OSError,subprocess.TimeoutExpired): return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()] if result.returncode==0 else []

def collect_inventory()->Inventory:
    if shutil.which("dpkg-query"):
        packages=_run(["dpkg-query","-W","-f=%{binary:Package}\\n"]); manager="dpkg"
    elif shutil.which("rpm"): packages=_run(["rpm","-qa","--qf","%{NAME}\\n"]); manager="rpm"
    else: packages,manager=[],"unsupported"
    raw=_run(["systemctl","list-unit-files","--type=service","--no-legend","--no-pager"])
    services=tuple(sorted({line.split()[0].removesuffix(".service") for line in raw if line.split()}))
    return Inventory(tuple(sorted(set(packages))),services,manager)

def assess_profile(inventory:Inventory,profile:dict)->dict:
    rp=set(profile.get("required_packages",[])); ap=set(profile.get("allowed_packages",[]))
    rs=set(profile.get("required_services",[])); ass=set(profile.get("allowed_services",[]))
    packages,services=set(inventory.packages),set(inventory.services)
    extra_p=sorted(packages-ap) if ap else []; extra_s=sorted(services-ass) if ass else []
    missing_p,missing_s=sorted(rp-packages),sorted(rs-services)
    denominator=max(1,len(ap)+len(ass)+len(rp)+len(rs))
    penalty=len(extra_p)+len(extra_s)+2*(len(missing_p)+len(missing_s))
    score=max(0,round(100*(1-min(denominator,penalty)/denominator),2))
    return {"score_type":"profile_alignment_not_security_score","score":score,"package_manager":inventory.package_manager,
            "unexpected_packages":extra_p,"unexpected_services":extra_s,"missing_required_packages":missing_p,
            "missing_required_services":missing_s,
            "recommendations":[{"action":"REVIEW_ONLY","target":x,"reason":"not in approved profile"} for x in extra_p+extra_s],
            "automatic_changes_made":False}

def inventory_json(inventory:Inventory)->dict:
    return {"package_manager":inventory.package_manager,"packages":list(inventory.packages),"services":list(inventory.services)}

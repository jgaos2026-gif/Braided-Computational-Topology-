"""Read-only Linux inventory and profile assessment. Never alters the host."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class Inventory:
    packages: tuple[str, ...]
    services: tuple[str, ...]
    package_manager: str
    complete: bool = True
    errors: tuple[str, ...] = ()


def _run(command: list[str], timeout: int = 20) -> tuple[list[str], str | None]:
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return [], command[0] + "_TIMEOUT"
    except OSError as exc:
        return [], command[0] + "_" + type(exc).__name__
    if result.returncode != 0:
        return [], command[0] + "_EXIT_" + str(result.returncode)
    return [line.strip() for line in result.stdout.splitlines() if line.strip()], None


def collect_inventory() -> Inventory:
    errors: list[str] = []
    if shutil.which("dpkg-query"):
        packages, error = _run(["dpkg-query", "-W", "-f=\${binary:Package}\\n"])
        manager = "dpkg"
        if error:
            errors.append(error)
    elif shutil.which("rpm"):
        packages, error = _run(["rpm", "-qa", "--qf", "%{NAME}\\n"])
        manager = "rpm"
        if error:
            errors.append(error)
    else:
        packages, manager = [], "unsupported"
        errors.append("PACKAGE_MANAGER_UNAVAILABLE")

    if shutil.which("systemctl"):
        raw_services, error = _run(["systemctl", "list-unit-files", "--type=service", "--no-legend", "--no-pager"])
        if error:
            errors.append(error)
        services = tuple(sorted({
            line.split()[0].removesuffix(".service")
            for line in raw_services if line.split()
        }))
    else:
        services = ()
        errors.append("SYSTEMCTL_UNAVAILABLE")

    return Inventory(
        tuple(sorted(set(packages))),
        services,
        manager,
        complete=not errors,
        errors=tuple(errors),
    )


def assess_profile(inventory: Inventory, profile: dict) -> dict:
    if not isinstance(profile, dict):
        raise ValueError("profile must be an object")

    def names(field: str) -> set[str]:
        value = profile.get(field, [])
        if not isinstance(value, (list, tuple)) or any(not isinstance(x, str) or not x for x in value):
            raise ValueError(field + " must contain non-empty strings")
        return set(value)

    required_packages = names("required_packages")
    allowed_packages = names("allowed_packages")
    required_services = names("required_services")
    allowed_services = names("allowed_services")
    packages, services = set(inventory.packages), set(inventory.services)
    extra_packages = sorted(packages - allowed_packages) if allowed_packages else []
    extra_services = sorted(services - allowed_services) if allowed_services else []
    missing_packages = sorted(required_packages - packages)
    missing_services = sorted(required_services - services)

    denominator = max(1, len(allowed_packages) + len(allowed_services)
                      + len(required_packages) + len(required_services))
    penalty = len(extra_packages) + len(extra_services) + 2 * (len(missing_packages) + len(missing_services))
    score = max(0, round(100 * (1 - min(denominator, penalty) / denominator), 2))
    complete = inventory.complete and inventory.package_manager != "unsupported"
    return {
        "assessment_state": "COMPLETE_REVIEW" if complete else "INCOMPLETE_REVIEW",
        "score_type": "profile_alignment_not_security_score",
        "score": score if complete else None,
        "package_manager": inventory.package_manager,
        "inventory_errors": list(inventory.errors),
        "unexpected_packages": extra_packages,
        "unexpected_services": extra_services,
        "missing_required_packages": missing_packages,
        "missing_required_services": missing_services,
        "recommendations": [
            {"action": "REVIEW_ONLY", "target": item, "reason": "not in approved profile"}
            for item in extra_packages + extra_services
        ],
        "automatic_changes_made": False,
    }


def inventory_json(inventory: Inventory) -> dict:
    return {
        "package_manager": inventory.package_manager,
        "packages": list(inventory.packages),
        "services": list(inventory.services),
        "complete": inventory.complete,
        "errors": list(inventory.errors),
    }

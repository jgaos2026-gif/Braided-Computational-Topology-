from __future__ import annotations

import importlib.util
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable)


def load_module(name: str, relative_path: str):
    module_path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


braid = load_module("braid_topology_stress", "scripts/braid_topology.py")
protection = load_module("protection_node_stress", "scripts/jgaos_protection_node.py")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def expect_fault(callback, message: str) -> None:
    try:
        callback()
    except braid.TopologicalMismatchFault:
        return
    raise AssertionError(message)


def assert_no_forbidden_source_terms() -> None:
    forbidden = [
        "git pull",
        "git fetch",
        "git clone",
        "Invoke-WebRequest",
        "Invoke-RestMethod",
        "Start-BitsTransfer",
        "System.Net.WebClient",
        "requests",
        "urllib",
        "socket",
        "telnetlib",
        "ftplib",
        "hack_back = $true",
        "repo_pulls_enabled = $true",
        "external_actions_enabled = $true",
    ]
    for path in [ROOT / "WATCHDOG.ps1", ROOT / "scripts" / "braid_topology.py", ROOT / "scripts" / "jgaos_protection_node.py"]:
        source = path.read_text(encoding="utf-8", errors="replace")
        lowered = source.lower()
        for term in forbidden:
            require(term.lower() not in lowered, f"forbidden term {term!r} found in {path.name}")


def stress_braid_kernel() -> None:
    rng = random.Random(670712800)
    for strand_count in range(2, 8):
        expect_fault(
            lambda count=strand_count: braid.braid_word(count, [braid.sigma(count)]),
            f"sigma_{strand_count} must fail for B_{strand_count}",
        )
        expect_fault(
            lambda count=strand_count: braid.braid_word(count, [braid.sigma(0)]),
            "sigma_0 must fail closed",
        )

    for _ in range(250):
        strand_count = rng.randint(3, 8)
        length = rng.randint(0, 18)
        generators = []
        for _item in range(length):
            index = rng.randint(1, strand_count - 1)
            generator = braid.sigma(index) if rng.choice([True, False]) else braid.sigma_inv(index)
            generators.append(generator)
        word = braid.braid_word(strand_count, generators)
        normalized_once = braid.reduce_to_normal_form(word)
        normalized_twice = braid.reduce_to_normal_form(normalized_once)
        require(normalized_once.generators == normalized_twice.generators, "normal form must be idempotent under stress")
        require(braid.verify_reverse(word), "generated inverse must restore identity under stress")

        if word.generators and module_has_non_identity_normal_form(word):
            wrong_index = 1 if word.generators[-1].index != 1 else min(2, strand_count - 1)
            wrong_reverse = braid.braid_word(strand_count, [braid.sigma(wrong_index)])
            if not braid.verify_reverse(word, wrong_reverse):
                pass
            else:
                quarantine = braid.quarantine_neighborhood("unexpected reverse certification", word)
                require(len(quarantine.evidence_hash) == 64, "unexpected certification must still be containable")

        quarantine = braid.quarantine_neighborhood("stress mismatch", word)
        require(len(quarantine.evidence_hash) == 64, "quarantine evidence hash must be sha256 length")
        require(quarantine.boundary == "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK", "quarantine boundary changed")

    known_word = braid.braid_word(3, [braid.sigma(1), braid.sigma(2)])
    known_wrong_reverse = braid.braid_word(3, [braid.sigma_inv(1)])
    require(not braid.verify_reverse(known_word, known_wrong_reverse), "known wrong reverse certified recovery")

    left = braid.braid_word(4, [braid.sigma(1)], policy_version="A")
    right = braid.braid_word(4, [braid.sigma(1)], policy_version="B")
    expect_fault(lambda: left.compose(right), "different policy versions must not compose")


def stress_relation_guardrails() -> None:
    for strand_count in range(3, 7):
        for index in range(1, strand_count - 1):
            left = braid.braid_word(strand_count, [braid.sigma(index), braid.sigma(index + 1), braid.sigma(index)])
            right = braid.braid_word(strand_count, [braid.sigma(index + 1), braid.sigma(index), braid.sigma(index + 1)])
            require(braid.is_braid_relation_reordering(left, right), "Artin relation failed under sweep")

            bad = braid.braid_word(strand_count, [braid.sigma(index + 1), braid.sigma(index)])
            good = braid.braid_word(strand_count, [braid.sigma(index), braid.sigma(index + 1)])
            require(not braid.is_braid_relation_reordering(good, bad), "unsafe adjacent swap was accepted")


def stress_knotted_paired_topology() -> None:
    topology = braid.paired_node_topology()
    require(topology["topology"] == "KNOTTED_PAIRED_NODE_TOPOLOGY_V1", "paired topology missing")
    require("BUILDER_REPAIR" in topology["commutative_pairs"], "builder/repair pair must commute")
    require("COOLER_VERIFIER" in topology["commutative_pairs"], "cooler/verifier pair must commute")
    require("HUNTER_CHECKER" in topology["noncommutative_pairs"], "hunter/checker must remain ordered")

    pairs = {pair.pair_id: pair for pair in braid.default_node_pairs()}
    require(
        braid.are_node_events_commutative(pairs["BUILDER_REPAIR"], "build", "repair"),
        "builder and repair safe events should commute",
    )
    require(
        not braid.are_node_events_commutative(pairs["HUNTER_CHECKER"], "verify", "observe"),
        "hunter/checker ordering must not commute",
    )

    word = braid.braid_word(5, [braid.sigma(1), braid.sigma(3), braid.sigma_inv(1), braid.sigma(2)])
    knot = braid.close_braid_to_knot(
        word,
        "persistent_recovery_obligation",
        ["STITCH_BRICK", "GAS_BUILDER", "GAS_REPAIR", "GAS_VERIFIER"],
    )
    require(knot.state == "PERSISTENT_UNRESOLVED", "knot must stay persistent until proof release")
    require(knot.release_requires == "VERIFY_VALIDATE_CERTIFY_RESOLUTION_PROOF", "knot release proof missing")
    require(len(knot.invariant_hash) == 64, "knot invariant hash must be sha256 length")
    expect_fault(
        lambda: braid.close_braid_to_knot(word, "bad_empty_knot", []),
        "empty knot components must fail closed",
    )

    topology_file = json.loads((ROOT / "data" / "jgaos_node_topology.json").read_text(encoding="utf-8-sig"))
    json_topology = topology_file["knotted_paired_topology"]
    require(json_topology["id"] == "KNOTTED_PAIRED_NODE_TOPOLOGY_V1", "JSON paired topology missing")
    require(json_topology["boundary"] == "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK", "JSON boundary changed")
    require(json_topology["knot_policy"]["release_requires"] == "VERIFY_VALIDATE_CERTIFY_RESOLUTION_PROOF", "JSON knot release proof missing")
    require("OFF_PLANET_SIMULATED" in json_topology["adversary_origin_simulations"], "off-planet simulation marker missing")


def stress_gas_flood_and_adversaries() -> None:
    rng = random.Random(9001)
    event_types = ["build", "repair", "cool", "verify", "observe", "quarantine", "malform", "restore"]
    origins = ["LOCAL_SIMULATED", "ON_PLANET_SIMULATED", "OFF_PLANET_SIMULATED", "UNKNOWN_SIMULATED", "SPOOFED_DEEP_SPACE"]
    claimed_pairs = ["BUILDER_REPAIR", "COOLER_VERIFIER", "HUNTER_CHECKER", "TRUTH_PHOENIX", "NO_SUCH_PAIR"]
    events = []
    for index in range(500):
        events.append(
            braid.FloodEvent(
                origin=rng.choice(origins),
                pressure=rng.randint(-25, 140),
                payload=f"payload-{index}-{rng.randint(1, 999999)}",
                claimed_pair=rng.choice(claimed_pairs),
                event_type=rng.choice(event_types),
            )
        )

    report = braid.flood_system_with_gas(events)
    require(report.boundary == "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK", "GAS flood boundary changed")
    require(report.quarantined > 0, "corrupt/adversary flood should quarantine events")
    require(report.cooled > 0, "overpressure flood should trigger cooling")
    require(report.verified >= 0 and report.repaired >= 0 and report.built >= 0, "role counters must stay nonnegative")
    require(report.accepted + report.quarantined == len(events), "every flood event must be decided")
    require(len(report.evidence_hash) == 64, "flood report evidence hash must be sha256 length")

    clean_events = [
        braid.FloodEvent("LOCAL_SIMULATED", 10, "builder-clean", "BUILDER_REPAIR", "build"),
        braid.FloodEvent("ON_PLANET_SIMULATED", 20, "repair-clean", "BUILDER_REPAIR", "repair"),
        braid.FloodEvent("OFF_PLANET_SIMULATED", 30, "verify-clean", "COOLER_VERIFIER", "verify"),
        braid.FloodEvent("OFF_PLANET_SIMULATED", 90, "cool-overpressure", "COOLER_VERIFIER", "cool"),
    ]
    clean_report = braid.flood_system_with_gas(clean_events)
    require(clean_report.accepted == 4, "clean local/off-planet simulated defensive events should be accepted")
    require(clean_report.quarantined == 0, "clean defensive events should not quarantine")
    require(clean_report.built == 1 and clean_report.repaired == 1 and clean_report.verified == 1, "GAS role counters wrong")


def module_has_non_identity_normal_form(word) -> bool:
    return len(braid.reduce_to_normal_form(word).generators) > 0


def stress_protection_node_state() -> None:
    state = protection.load_state()
    require(state["hack_back"] is False, "protection node hack-back must stay false")
    require(state["mode"] == "LOCAL_DEFENSIVE_CONTROL_ONLY", "protection node mode changed")
    require(state["stitch_brick_family"]["source_boundary"] == "SB670_REMAINS_OWNER_NAMED_SOURCE_PENDING", "SB670 boundary lost")
    require(state["triad_recovery"]["mode"] == "OWNER_GATED_STANDBY", "triad recovery must stay owner-gated")
    require("Pheno9x Master Patroll" in state["phenox_master_patrol_aliases"], "Phenox alias missing")


def stress_watchdog_temp_output() -> None:
    with tempfile.TemporaryDirectory(prefix="iroonlink3-worst-case-") as tmp:
        command = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "WATCHDOG.ps1"),
            "-Once",
            "-OutputRoot",
            tmp,
            "-Actor",
            "WorstCaseHarness",
        ]
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=45)
        require(completed.returncode == 0, completed.stderr or completed.stdout)
        status_path = Path(tmp) / "reports" / "WatchdogStatus.json"
        ledger_path = Path(tmp) / "proof" / "watchdog_ledger.jsonl"
        require(status_path.exists(), "watchdog stress status missing")
        require(ledger_path.exists(), "watchdog stress ledger missing")
        status = json.loads(status_path.read_text(encoding="utf-8-sig"))
        require(status["hack_back"] is False, "watchdog hack-back changed")
        require(status["repo_pulls_enabled"] is False, "watchdog repo pulls changed")
        require(status["external_actions_enabled"] is False, "watchdog external actions changed")
        require(status["topology"]["recovery_triad"]["id"] == "STITCH_BRICK_TRIAD_RECOVERY", "triad recovery missing")
        require(
            status["phoenix_master_patrol"]["stitch_brick_family_recovery"]["source_boundary"]
            == "SB670_REMAINS_OWNER_NAMED_SOURCE_PENDING",
            "watchdog SB670 source-pending boundary lost",
        )


def main() -> None:
    assert_no_forbidden_source_terms()
    stress_braid_kernel()
    stress_relation_guardrails()
    stress_knotted_paired_topology()
    stress_gas_flood_and_adversaries()
    stress_protection_node_state()
    stress_watchdog_temp_output()
    print("Worst-case adversarial stress verification passed.")


if __name__ == "__main__":
    main()

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "braid_topology.py"

spec = importlib.util.spec_from_file_location("braid_topology", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def expect_fault(callback, message: str) -> None:
    try:
        callback()
    except module.TopologicalMismatchFault:
        return
    raise AssertionError(message)


def main() -> None:
    identity = module.braid_word(3, [module.sigma(1), module.sigma_inv(1)])
    require(module.reduce_to_normal_form(identity).generators == (), "sigma_i sigma_i^-1 must reduce to identity")

    inverse_identity = module.braid_word(3, [module.sigma_inv(2), module.sigma(2)])
    require(module.reduce_to_normal_form(inverse_identity).generators == (), "sigma_i^-1 sigma_i must reduce to identity")

    distant_a = module.braid_word(4, [module.sigma(3), module.sigma(1)])
    distant_b = module.braid_word(4, [module.sigma(1), module.sigma(3)])
    require(module.is_braid_relation_reordering(distant_a, distant_b), "distant generators should commute")

    adjacent_swap_a = module.braid_word(3, [module.sigma(1), module.sigma(2)])
    adjacent_swap_b = module.braid_word(3, [module.sigma(2), module.sigma(1)])
    require(
        not module.is_braid_relation_reordering(adjacent_swap_a, adjacent_swap_b),
        "adjacent generators must not arbitrarily swap",
    )

    artin_left = module.braid_word(3, [module.sigma(1), module.sigma(2), module.sigma(1)])
    artin_right = module.braid_word(3, [module.sigma(2), module.sigma(1), module.sigma(2)])
    require(module.is_braid_relation_reordering(artin_left, artin_right), "Artin braid relation should be recognized")

    normalized = module.reduce_to_normal_form(module.braid_word(4, [module.sigma(3), module.sigma(1), module.sigma_inv(1)]))
    require(
        module.reduce_to_normal_form(normalized).generators == normalized.generators,
        "normalization must be idempotent",
    )

    expect_fault(lambda: module.braid_word(3, [module.sigma(3)]), "out-of-range generator must fail closed")

    word = module.braid_word(4, [module.sigma(1), module.sigma(2), module.sigma_inv(3), module.sigma(1)])
    require(module.verify_reverse(word), "word followed by generated inverse must restore identity")

    wrong_reverse = module.braid_word(4, [module.sigma_inv(1)])
    require(not module.verify_reverse(word, wrong_reverse), "wrong reverse must not verify")

    quarantine = module.quarantine_neighborhood("topological mismatch", word, neighborhood=[1, 2])
    require(quarantine.boundary == "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK", "quarantine boundary mismatch")
    require(quarantine.release_requires == "OWNER_APPROVED_RESOLUTION_PROOF", "quarantine release proof missing")
    require(len(quarantine.evidence_hash) == 64, "quarantine must carry deterministic evidence hash")

    source = MODULE_PATH.read_text(encoding="utf-8")
    forbidden_terms = ["Invoke-WebRequest", "Invoke-RestMethod", "git pull", "requests", "socket"]
    for term in forbidden_terms:
        require(term not in source, f"braid kernel includes forbidden term: {term}")

    print("Braided Computational Topology kernel verification passed.")


if __name__ == "__main__":
    main()


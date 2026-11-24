from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Iterable, Tuple


class CrossingDirection(Enum):
    FORWARD = 1
    INVERSE = -1


@dataclass(frozen=True)
class Generator:
    index: int
    direction: CrossingDirection = CrossingDirection.FORWARD

    def inverse(self) -> "Generator":
        next_direction = (
            CrossingDirection.INVERSE
            if self.direction is CrossingDirection.FORWARD
            else CrossingDirection.FORWARD
        )
        return Generator(index=self.index, direction=next_direction)

    def symbol(self) -> str:
        suffix = "" if self.direction is CrossingDirection.FORWARD else "^-1"
        return f"sigma_{self.index}{suffix}"


@dataclass(frozen=True)
class BraidWord:
    strand_count: int
    generators: Tuple[Generator, ...]
    topology_profile: str = "BCT_CLASSICAL_V1"
    policy_version: str = "LOCAL_DEFENSIVE_POLICY_V1"

    def __post_init__(self) -> None:
        if self.strand_count < 2:
            raise TopologicalMismatchFault(
                "strand_count must be at least 2",
                {"strand_count": self.strand_count},
            )
        for generator in self.generators:
            validate_generator(self.strand_count, generator)

    def compose(self, other: "BraidWord") -> "BraidWord":
        require_same_context(self, other)
        return BraidWord(
            self.strand_count,
            self.generators + other.generators,
            self.topology_profile,
            self.policy_version,
        )

    def inverse(self) -> "BraidWord":
        return BraidWord(
            self.strand_count,
            tuple(generator.inverse() for generator in reversed(self.generators)),
            self.topology_profile,
            self.policy_version,
        )

    def permutation(self) -> Tuple[int, ...]:
        strands = list(range(1, self.strand_count + 1))
        for generator in self.generators:
            left = generator.index - 1
            strands[left], strands[left + 1] = strands[left + 1], strands[left]
        return tuple(strands)

    def canonical_identity(self) -> str:
        normal = reduce_to_normal_form(self)
        payload = {
            "strand_count": normal.strand_count,
            "generators": [(item.index, item.direction.value) for item in normal.generators],
            "topology_profile": normal.topology_profile,
            "policy_version": normal.policy_version,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def as_symbols(self) -> Tuple[str, ...]:
        return tuple(generator.symbol() for generator in self.generators)


@dataclass(frozen=True)
class BraidSpec:
    name: str
    strand_roles: Tuple[str, ...]
    allowed_generators: frozenset[int]
    retained_invariants: Tuple[str, ...]
    permitted_relations: Tuple[str, ...]
    inverse_policy: str
    closure_policy: str
    failure_policy: str
    computational_purpose: str


@dataclass(frozen=True)
class QuarantineRecord:
    reason: str
    affected_generators: Tuple[str, ...]
    evidence_hash: str
    boundary: str = "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK"
    release_requires: str = "OWNER_APPROVED_RESOLUTION_PROOF"


@dataclass(frozen=True)
class NodePair:
    pair_id: str
    left: str
    right: str
    relation: str
    commutative: bool
    allowed_events: Tuple[str, ...]


@dataclass(frozen=True)
class KnotRecord:
    knot_id: str
    braid_identity: str
    relationship: str
    components: Tuple[str, ...]
    invariant_hash: str
    state: str = "PERSISTENT_UNRESOLVED"
    release_requires: str = "VERIFY_VALIDATE_CERTIFY_RESOLUTION_PROOF"


@dataclass(frozen=True)
class FloodEvent:
    origin: str
    pressure: int
    payload: str
    claimed_pair: str
    event_type: str


@dataclass(frozen=True)
class FloodReport:
    accepted: int
    quarantined: int
    repaired: int
    cooled: int
    verified: int
    built: int
    evidence_hash: str
    boundary: str = "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK"


class TopologicalMismatchFault(Exception):
    def __init__(self, message: str, evidence: dict | None = None):
        super().__init__(message)
        self.evidence = evidence or {}


def sigma(index: int) -> Generator:
    return Generator(index=index, direction=CrossingDirection.FORWARD)


def sigma_inv(index: int) -> Generator:
    return Generator(index=index, direction=CrossingDirection.INVERSE)


def validate_generator(strand_count: int, generator: Generator) -> None:
    if generator.index < 1 or generator.index >= strand_count:
        raise TopologicalMismatchFault(
            "generator index outside braid bounds",
            {
                "strand_count": strand_count,
                "generator": asdict(generator) | {"direction": generator.direction.name},
            },
        )


def require_same_context(left: BraidWord, right: BraidWord) -> None:
    if (
        left.strand_count != right.strand_count
        or left.topology_profile != right.topology_profile
        or left.policy_version != right.policy_version
    ):
        raise TopologicalMismatchFault(
            "braid words use different topology contexts",
            {"left": braid_evidence(left), "right": braid_evidence(right)},
        )


def braid_word(
    strand_count: int,
    generators: Iterable[Generator],
    topology_profile: str = "BCT_CLASSICAL_V1",
    policy_version: str = "LOCAL_DEFENSIVE_POLICY_V1",
) -> BraidWord:
    return BraidWord(strand_count, tuple(generators), topology_profile, policy_version)


def reduce_to_normal_form(word: BraidWord) -> BraidWord:
    generators = list(word.generators)
    changed = True
    while changed:
        changed = False
        generators, cancelled = cancel_inverse_pairs(generators)
        changed = changed or cancelled
        generators, commuted = sort_distant_commuting_generators(generators)
        changed = changed or commuted
        generators, braided = orient_artin_triples(generators)
        changed = changed or braided
    return BraidWord(word.strand_count, tuple(generators), word.topology_profile, word.policy_version)


def cancel_inverse_pairs(generators: list[Generator]) -> tuple[list[Generator], bool]:
    output: list[Generator] = []
    changed = False
    for generator in generators:
        if output and output[-1].index == generator.index and output[-1].direction.value + generator.direction.value == 0:
            output.pop()
            changed = True
        else:
            output.append(generator)
    return output, changed


def sort_distant_commuting_generators(generators: list[Generator]) -> tuple[list[Generator], bool]:
    output = generators[:]
    changed = False
    index = 0
    while index < len(output) - 1:
        left = output[index]
        right = output[index + 1]
        if abs(left.index - right.index) >= 2 and generator_key(right) < generator_key(left):
            output[index], output[index + 1] = right, left
            changed = True
            index = max(index - 1, 0)
            continue
        index += 1
    return output, changed


def orient_artin_triples(generators: list[Generator]) -> tuple[list[Generator], bool]:
    output = generators[:]
    changed = False
    index = 0
    while index < len(output) - 2:
        a, b, c = output[index : index + 3]
        if a.direction == b.direction == c.direction and a.index == c.index and abs(a.index - b.index) == 1:
            lower = min(a.index, b.index)
            higher = max(a.index, b.index)
            canonical = [
                Generator(lower, a.direction),
                Generator(higher, a.direction),
                Generator(lower, a.direction),
            ]
            if output[index : index + 3] != canonical:
                output[index : index + 3] = canonical
                changed = True
        index += 1
    return output, changed


def generator_key(generator: Generator) -> tuple[int, int]:
    return (generator.index, generator.direction.value)


def is_braid_relation_reordering(original: BraidWord, candidate: BraidWord) -> bool:
    require_same_context(original, candidate)
    if original.permutation() != candidate.permutation():
        return False
    return reduce_to_normal_form(original).generators == reduce_to_normal_form(candidate).generators


def verify_reverse(word: BraidWord, reverse: BraidWord | None = None) -> bool:
    reverse_word = reverse or word.inverse()
    require_same_context(word, reverse_word)
    restored = reduce_to_normal_form(word.compose(reverse_word))
    return len(restored.generators) == 0 and restored.permutation() == tuple(range(1, restored.strand_count + 1))


def quarantine_neighborhood(reason: str, word: BraidWord, neighborhood: Iterable[int] | None = None) -> QuarantineRecord:
    selected = set(neighborhood or [generator.index for generator in word.generators])
    affected = tuple(generator.symbol() for generator in word.generators if generator.index in selected)
    evidence_payload = {
        "reason": reason,
        "word": braid_evidence(word),
        "affected": affected,
        "boundary": "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK",
    }
    evidence_hash = hashlib.sha256(
        json.dumps(evidence_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return QuarantineRecord(reason=reason, affected_generators=affected, evidence_hash=evidence_hash)


def braid_evidence(word: BraidWord) -> dict:
    return {
        "strand_count": word.strand_count,
        "generators": word.as_symbols(),
        "permutation": word.permutation(),
        "canonical_identity": word.canonical_identity(),
        "topology_profile": word.topology_profile,
        "policy_version": word.policy_version,
    }


def default_node_pairs() -> Tuple[NodePair, ...]:
    return (
        NodePair(
            "BUILDER_REPAIR",
            "GAS_BUILDER",
            "GAS_REPAIR",
            "build_then_repair_or_repair_then_build_when_payload_hash_matches",
            True,
            ("build", "repair", "verify"),
        ),
        NodePair(
            "COOLER_VERIFIER",
            "GAS_COOLER",
            "GAS_VERIFIER",
            "cooling_and_verification_are_commutative_for_same_evidence_hash",
            True,
            ("cool", "verify"),
        ),
        NodePair(
            "HUNTER_CHECKER",
            "HUNTER",
            "CHECKER",
            "hunter_finds_checker_verifies_no_self_promotion",
            False,
            ("observe", "verify", "quarantine"),
        ),
        NodePair(
            "TRUTH_PHOENIX",
            "TRUTH",
            "PHOENIX",
            "truth_must_verify_before_phoenix_restores",
            False,
            ("verify", "restore", "record_proof"),
        ),
    )


def paired_node_topology() -> dict:
    pairs = default_node_pairs()
    return {
        "topology": "KNOTTED_PAIRED_NODE_TOPOLOGY_V1",
        "boundary": "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK",
        "pairs": [asdict(pair) for pair in pairs],
        "commutative_pairs": tuple(pair.pair_id for pair in pairs if pair.commutative),
        "noncommutative_pairs": tuple(pair.pair_id for pair in pairs if not pair.commutative),
        "gas_roles": ("GAS_BUILDER", "GAS_REPAIR", "GAS_COOLER", "GAS_VERIFIER"),
        "adversary_origins": ("ON_PLANET_SIMULATED", "OFF_PLANET_SIMULATED", "UNKNOWN_SIMULATED"),
    }


def close_braid_to_knot(word: BraidWord, relationship: str, components: Iterable[str]) -> KnotRecord:
    component_tuple = tuple(components)
    if not component_tuple:
        raise TopologicalMismatchFault("knot closure requires at least one component", braid_evidence(word))
    payload = {
        "identity": word.canonical_identity(),
        "relationship": relationship,
        "components": component_tuple,
        "permutation": word.permutation(),
        "boundary": "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK",
    }
    invariant_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return KnotRecord(
        knot_id=f"KNOT-{invariant_hash[:16]}",
        braid_identity=word.canonical_identity(),
        relationship=relationship,
        components=component_tuple,
        invariant_hash=invariant_hash,
    )


def are_node_events_commutative(pair: NodePair, first_event: str, second_event: str) -> bool:
    return pair.commutative and first_event in pair.allowed_events and second_event in pair.allowed_events


def flood_system_with_gas(events: Iterable[FloodEvent], pairs: Iterable[NodePair] | None = None) -> FloodReport:
    pair_map = {pair.pair_id: pair for pair in (tuple(pairs) if pairs is not None else default_node_pairs())}
    accepted = quarantined = repaired = cooled = verified = built = 0
    evidence = []
    for event in events:
        pair = pair_map.get(event.claimed_pair)
        event_record = asdict(event)
        if pair is None or event.event_type not in pair.allowed_events or event.pressure < 0 or event.pressure > 100:
            quarantined += 1
            event_record["decision"] = "QUARANTINE"
        elif event.origin not in {"ON_PLANET_SIMULATED", "OFF_PLANET_SIMULATED", "LOCAL_SIMULATED"}:
            quarantined += 1
            event_record["decision"] = "QUARANTINE_UNKNOWN_ORIGIN"
        elif event.pressure >= 85 and event.event_type != "cool":
            quarantined += 1
            cooled += 1
            event_record["decision"] = "PRESSURE_QUARANTINE_AND_COOL"
        else:
            accepted += 1
            repaired += 1 if event.event_type == "repair" else 0
            cooled += 1 if event.event_type == "cool" else 0
            verified += 1 if event.event_type == "verify" else 0
            built += 1 if event.event_type == "build" else 0
            event_record["decision"] = "ACCEPT_LOCAL_DEFENSIVE"
        evidence.append(event_record)
    evidence_hash = hashlib.sha256(
        json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return FloodReport(
        accepted=accepted,
        quarantined=quarantined,
        repaired=repaired,
        cooled=cooled,
        verified=verified,
        built=built,
        evidence_hash=evidence_hash,
    )

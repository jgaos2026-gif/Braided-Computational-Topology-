"""Bounded algebraic/topological descriptors for the BCT Computer.

Research/reference code only. This module does not authenticate, authorize, or
protect physical systems.
"""
from __future__ import annotations
import hashlib
import json
import re
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Iterable, Mapping, Sequence

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_FreeWord = tuple[int, ...]
_Automorphism = tuple[_FreeWord, ...]


def _validate_canonical_value(value: Any, path: str = "$") -> None:
    """Accept a portable JSON subset: string keys, safe integers, no floats."""
    if value is None or isinstance(value, (str, bool)):
        return
    if isinstance(value, int) and not isinstance(value, bool):
        if abs(value) > 9_007_199_254_740_991:
            raise ValueError(f"integer outside portable exact range at {path}")
        return
    if isinstance(value, float):
        raise ValueError(f"floating-point values are not canonical at {path}; use decimal strings")
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_canonical_value(item, f"{path}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"object keys must be strings at {path}")
            _validate_canonical_value(item, f"{path}.{key}")
        return
    raise ValueError(f"unsupported canonical value at {path}: {type(value).__name__}")


def _canonical_json(value: Any) -> bytes:
    _validate_canonical_value(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _require_digest(value: str, name: str) -> str:
    if not isinstance(value, str) or not _HEX64.fullmatch(value):
        raise ValueError(f"{name} must be a lowercase SHA-256 hex digest")
    return value


def _reduce(word: Iterable[int]) -> _FreeWord:
    stack: list[int] = []
    for token in word:
        if not isinstance(token, int) or isinstance(token, bool) or token == 0:
            raise ValueError("free-group tokens must be nonzero integers")
        if stack and stack[-1] == -token:
            stack.pop()
        else:
            stack.append(token)
    return tuple(stack)


def _inverse(word: _FreeWord) -> _FreeWord:
    return tuple(-x for x in reversed(word))


def _substitute(word: _FreeWord, images: _Automorphism, budget: int) -> _FreeWord:
    out: list[int] = []
    for token in word:
        image = images[abs(token) - 1]
        out.extend(image if token > 0 else _inverse(image))
        if len(out) > budget:
            raise ValueError("Artin action expansion budget exceeded")
    return _reduce(out)


def _compose(left: _Automorphism, right: _Automorphism,
             budget: int = 100_000) -> _Automorphism:
    """Return left after right: (left o right)(x), under a total token budget."""
    result: list[_FreeWord] = []
    total = 0
    for image in right:
        mapped = _substitute(image, left, budget - total)
        total += len(mapped)
        if total > budget:
            raise ValueError("Artin action expansion budget exceeded")
        result.append(mapped)
    return tuple(result)


def _identity(n: int) -> _Automorphism:
    return tuple((i,) for i in range(1, n + 1))


def _generator(n: int, i: int, sign: int) -> _Automorphism:
    """Artin action: sigma_i(x_i)=x_i*x_(i+1)*x_i^-1; sigma_i(x_(i+1))=x_i."""
    images = list(_identity(n))
    if sign == 1:
        images[i - 1] = (i, i + 1, -i)
        images[i] = (i,)
    else:
        images[i - 1] = (i + 1,)
        images[i] = (-(i + 1), i, i + 1)
    return tuple(images)


@dataclass(frozen=True)
class BraidWord:
    """Artin braid word: each crossing is (generator_index, sign)."""
    strands: int
    crossings: tuple[tuple[int, int], ...]

    def __post_init__(self) -> None:
        if (not isinstance(self.strands, int) or isinstance(self.strands, bool)
                or not 2 <= self.strands <= 64):
            raise ValueError("strands must be an integer in [2, 64]")
        if not isinstance(self.crossings, (tuple, list)):
            raise ValueError("crossings must be an ordered tuple or list")
        if len(self.crossings) > 4096:
            raise ValueError("crossing budget exceeded (maximum 4096)")
        normalized = []
        for item in self.crossings:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValueError("each crossing must be (generator_index, sign)")
            index, sign = item
            if (not isinstance(index, int) or isinstance(index, bool)
                    or not 1 <= index < self.strands):
                raise ValueError("generator index must be in [1, strands-1]")
            if (not isinstance(sign, int) or isinstance(sign, bool)
                    or sign not in (-1, 1)):
                raise ValueError("crossing sign must be integer +1 or -1")
            normalized.append((index, sign))
        object.__setattr__(self, "crossings", tuple(normalized))

    def action(self) -> _Automorphism:
        result = _identity(self.strands)
        for index, sign in self.crossings:
            result = _compose(result, _generator(self.strands, index, sign))
        return result

    def action_encoding(self) -> list[list[int]]:
        return [list(word) for word in self.action()]

    def exact_word_encoding(self) -> list[list[int]]:
        return [[i, sign] for i, sign in self.crossings]

    def tes(self, state_digest: str, policy_digest: str) -> str:
        """Structural fingerprint scoped to state and policy digests; not a signature."""
        payload = {
            "schema": "bct-tes-v1", "strands": self.strands,
            "artin_action": self.action_encoding(),
            "state_sha256": _require_digest(state_digest, "state_digest"),
            "policy_sha256": _require_digest(policy_digest, "policy_digest"),
        }
        return _sha256(_canonical_json(payload))

    def eth(self, events: Sequence[Mapping[str, Any]]) -> str:
        """Exact ordered trace fingerprint; event order is significant."""
        if not isinstance(events, (list, tuple)):
            raise ValueError("events must be an ordered list or tuple")
        if any(not isinstance(event, Mapping) for event in events):
            raise ValueError("each event must be a mapping with string keys")
        return _sha256(_canonical_json({
            "schema": "bct-eth-v1", "strands": self.strands,
            "crossings": self.exact_word_encoding(), "events": list(events),
        }))


def verify_artin_relations(strands: int) -> dict[str, Any]:
    """Check inverse, adjacent braid, and distant commutation relations on F_n."""
    if (not isinstance(strands, int) or isinstance(strands, bool)
            or not 2 <= strands <= 64):
        raise ValueError("strands must be an integer in [2, 64]")
    identity = _identity(strands)
    inverse_checks = braid_checks = commute_checks = 0
    for i in range(1, strands):
        positive, negative = _generator(strands, i, 1), _generator(strands, i, -1)
        if _compose(positive, negative) != identity or _compose(negative, positive) != identity:
            return {"valid": False, "failed": f"inverse:{i}"}
        inverse_checks += 2
    for i in range(1, strands - 1):
        left = _compose(_compose(_generator(strands, i, 1),
                                 _generator(strands, i + 1, 1)),
                        _generator(strands, i, 1))
        right = _compose(_compose(_generator(strands, i + 1, 1),
                                  _generator(strands, i, 1)),
                         _generator(strands, i + 1, 1))
        if left != right:
            return {"valid": False, "failed": f"braid:{i}"}
        braid_checks += 1
    for i in range(1, strands):
        for j in range(i + 2, strands):
            left = _compose(_generator(strands, i, 1), _generator(strands, j, 1))
            right = _compose(_generator(strands, j, 1), _generator(strands, i, 1))
            if left != right:
                return {"valid": False, "failed": f"commute:{i}:{j}"}
            commute_checks += 1
    return {
        "valid": True, "strands": strands, "inverse_checks": inverse_checks,
        "adjacent_braid_checks": braid_checks,
        "distant_commutation_checks": commute_checks,
        "total_checks": inverse_checks + braid_checks + commute_checks,
        "representation": "Artin action on a free group; bounded executable relation checks",
    }


@dataclass(frozen=True)
class SheetComplex:
    """Finite abstract simplicial complex; not a physical sheet or extra dimension."""
    simplices: tuple[tuple[str, ...], ...]
    max_dimension: int = 8
    max_simplices: int = 100_000

    def __post_init__(self) -> None:
        if (not isinstance(self.max_dimension, int) or isinstance(self.max_dimension, bool)
                or not 0 <= self.max_dimension <= 8):
            raise ValueError("max_dimension must be between 0 and 8")
        if (not isinstance(self.max_simplices, int) or isinstance(self.max_simplices, bool)
                or not 1 <= self.max_simplices <= 100_000):
            raise ValueError("max_simplices must be between 1 and 100000")
        if not isinstance(self.simplices, (tuple, list)):
            raise ValueError("simplices must be an ordered tuple or list")
        canonical: set[tuple[str, ...]] = set()
        for simplex in self.simplices:
            if not isinstance(simplex, (tuple, list)) or not simplex:
                raise ValueError("simplices must be non-empty vertex sequences")
            if any(not isinstance(v, str) or not v for v in simplex):
                raise ValueError("vertex identifiers must be non-empty strings")
            if len(set(simplex)) != len(simplex):
                raise ValueError("a simplex cannot repeat a vertex")
            ordered = tuple(sorted(simplex))
            if len(ordered) - 1 > self.max_dimension:
                raise ValueError("simplex exceeds max_dimension")
            canonical.add(ordered)
            if len(canonical) > self.max_simplices:
                raise ValueError("simplex budget exceeded")
        if len(canonical) != len(self.simplices):
            raise ValueError("duplicate simplices are not allowed")
        for simplex in canonical:
            for size in range(1, len(simplex)):
                for face in combinations(simplex, size):
                    if face not in canonical:
                        raise ValueError(f"missing face {face!r} required by simplex {simplex!r}")
        object.__setattr__(self, "simplices",
                           tuple(sorted(canonical, key=lambda s: (len(s), s))))

    @classmethod
    def from_maximal_simplices(cls, maximal_simplices: Iterable[Sequence[str]], *,
                               max_dimension: int = 8,
                               max_simplices: int = 100_000) -> "SheetComplex":
        if (not isinstance(max_dimension, int) or isinstance(max_dimension, bool)
                or not 0 <= max_dimension <= 8):
            raise ValueError("max_dimension must be between 0 and 8")
        if (not isinstance(max_simplices, int) or isinstance(max_simplices, bool)
                or not 1 <= max_simplices <= 100_000):
            raise ValueError("max_simplices must be between 1 and 100000")
        faces: set[tuple[str, ...]] = set()
        processed = 0
        for raw in maximal_simplices:
            processed += 1
            if processed > max_simplices:
                raise ValueError("maximal simplex input budget exceeded")
            if not isinstance(raw, (tuple, list)):
                raise ValueError("each maximal simplex must be a tuple or list of vertices")
            simplex = tuple(raw)
            if not simplex or any(not isinstance(v, str) or not v for v in simplex):
                raise ValueError("maximal simplices require non-empty string vertices")
            if len(simplex) - 1 > max_dimension:
                raise ValueError("simplex exceeds max_dimension")
            if len(set(simplex)) != len(simplex):
                raise ValueError("a simplex cannot repeat a vertex")
            simplex = tuple(sorted(simplex))
            if len(simplex) - 1 > max_dimension:
                raise ValueError("simplex exceeds max_dimension")
            for size in range(1, len(simplex) + 1):
                faces.update(combinations(simplex, size))
                if len(faces) > max_simplices:
                    raise ValueError("simplex budget exceeded")
        return cls(tuple(faces), max_dimension=max_dimension, max_simplices=max_simplices)

    @property
    def dimension(self) -> int:
        return max((len(s) - 1 for s in self.simplices), default=-1)

    @property
    def vertices(self) -> tuple[str, ...]:
        return tuple(sorted({v for s in self.simplices for v in s}))

    def digest(self) -> str:
        return _sha256(_canonical_json({
            "schema": "bct-sheet-complex-v1",
            "simplices": [list(s) for s in self.simplices],
        }))

    def summary(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for simplex in self.simplices:
            dim = str(len(simplex) - 1)
            counts[dim] = counts.get(dim, 0) + 1
        return {"dimension": self.dimension, "vertices": len(self.vertices),
                "simplices": len(self.simplices),
                "simplex_counts_by_dimension": counts, "sha256": self.digest()}

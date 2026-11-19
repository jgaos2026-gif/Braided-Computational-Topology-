"""Triaxial Möbius-style Braid Router (TMBR), experimental V1.

A finite 3x3x3 routing graph with a reversible twisted seam on the X axis.
This is a discrete graph model, not a claim of a physical Möbius manifold.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable, Sequence

Coord = tuple[int, int, int]
State = tuple[Coord, int]  # (cell, orientation parity)


@dataclass(frozen=True)
class RouteResult:
    states: tuple[State, ...]
    anchors: tuple[Coord, ...]

    @property
    def cells(self) -> tuple[Coord, ...]:
        return tuple(state[0] for state in self.states)

    @property
    def crossings(self) -> int:
        return sum(a[1] != b[1] for a, b in zip(self.states, self.states[1:]))

    @property
    def steps(self) -> int:
        return max(0, len(self.states) - 1)


def _coord(value: Sequence[int], label: str) -> Coord:
    if isinstance(value, (str, bytes)):
        raise ValueError(f"{label} must contain exactly three integer coordinates")
    try:
        if len(value) != 3:
            raise ValueError(f"{label} must contain exactly three integer coordinates")
        result = tuple(value)
    except TypeError as exc:
        raise ValueError(f"{label} must be a three-item coordinate sequence") from exc
    if any(type(v) is not int or not 0 <= v <= 2 for v in result):
        raise ValueError(f"{label} coordinates must be integers in the range 0..2")
    return result  # type: ignore[return-value]


def _neighbors(state: State, blocked: frozenset[Coord]) -> Iterable[State]:
    (x, y, z), parity = state
    # Stable ordering makes equal-length route selection reproducible.
    for axis in range(3):
        for delta in (-1, 1):
            point = [x, y, z]
            point[axis] += delta
            next_parity = parity
            if axis == 0 and point[0] not in (0, 1, 2):
                point[0] %= 3
                point[1] = 2 - point[1]  # reflected seam: the Möbius-style twist
                next_parity ^= 1
            elif point[axis] not in (0, 1, 2):
                continue
            cell = (point[0], point[1], point[2])
            if cell not in blocked:
                yield (cell, next_parity)


def _shortest_leg(start: State, goal: State, blocked: frozenset[Coord]) -> tuple[State, ...]:
    if start[0] in blocked or goal[0] in blocked:
        raise ValueError("start, goal, and required anchors cannot be blocked")
    queue = deque([start])
    parent: dict[State, State | None] = {start: None}
    while queue:
        current = queue.popleft()
        if current == goal:
            path: list[State] = []
            cursor: State | None = current
            while cursor is not None:
                path.append(cursor)
                cursor = parent[cursor]
            return tuple(reversed(path))
        for nxt in _neighbors(current, blocked):
            if nxt not in parent:
                parent[nxt] = current
                queue.append(nxt)
    raise ValueError("no valid route satisfies the topology and logic-knot constraints")


def compute_route(
    start: Sequence[int],
    end: Sequence[int],
    *,
    anchors: Sequence[Sequence[int]] = (),
    blocked_cells: Iterable[Sequence[int]] = (),
    start_parity: int = 0,
    end_parity: int | None = None,
) -> RouteResult:
    """Find a shortest route through required anchors in the twisted 3x3x3 graph.

    Anchors are ordered checkpoints. Blocked cells are logic-knot exclusions.
    Parity 0/1 records orientation state; crossing the X seam flips it.
    """
    source = _coord(start, "start")
    target = _coord(end, "end")
    if type(start_parity) is not int or start_parity not in (0, 1):
        raise ValueError("start_parity must be integer 0 or 1")
    if end_parity is not None and (type(end_parity) is not int or end_parity not in (0, 1)):
        raise ValueError("end_parity must be None, 0, or 1")
    checkpoints = tuple(_coord(a, "anchor") for a in anchors)
    blocked_list = tuple(_coord(c, "blocked cell") for c in blocked_cells)
    blocked = frozenset(blocked_list)
    if source in blocked or target in blocked or any(a in blocked for a in checkpoints):
        raise ValueError("start, goal, and required anchors cannot be blocked")

    waypoints = (source,) + checkpoints + (target,)
    current: State = (source, start_parity)
    combined: list[State] = [current]
    for index, waypoint in enumerate(waypoints[1:], start=1):
        final_leg = index == len(waypoints) - 1
        parity_options = (end_parity,) if final_leg and end_parity is not None else (0, 1)
        candidates: list[tuple[State, ...]] = []
        for parity in parity_options:
            try:
                candidates.append(_shortest_leg(current, (waypoint, parity), blocked))
            except ValueError:
                continue
        if not candidates:
            raise ValueError("no valid route satisfies the requested checkpoint and parity constraints")
        leg = min(candidates, key=lambda path: (len(path), path[-1][1]))
        combined.extend(leg[1:])
        current = leg[-1]
    return RouteResult(tuple(combined), checkpoints)


def verify_route(
    route: RouteResult,
    *,
    start: Sequence[int],
    end: Sequence[int],
    blocked_cells: Iterable[Sequence[int]] = (),
    start_parity: int = 0,
    end_parity: int | None = None,
) -> bool:
    """Independently check route endpoints, transitions, parity, and logic exclusions."""
    if not isinstance(route, RouteResult) or not route.states:
        return False
    try:
        source = _coord(start, "start")
        target = _coord(end, "end")
        blocked = frozenset(_coord(c, "blocked cell") for c in blocked_cells)
    except (TypeError, ValueError):
        return False
    if type(start_parity) is not int or start_parity not in (0, 1):
        return False
    if end_parity is not None and (type(end_parity) is not int or end_parity not in (0, 1)):
        return False
    try:
        for state in route.states:
            if (not isinstance(state, tuple) or len(state) != 2
                    or type(state[1]) is not int or state[1] not in (0, 1)
                    or _coord(state[0], "route cell") != state[0]):
                return False
        if route.states[0] != (source, start_parity) or route.states[-1][0] != target:
            return False
        if end_parity is not None and route.states[-1][1] != end_parity:
            return False
        if any(cell in blocked for cell, _ in route.states):
            return False
        for left, right in zip(route.states, route.states[1:]):
            if right not in set(_neighbors(left, blocked)):
                return False
        cells = route.cells
        cursor = 0
        for anchor in route.anchors:
            cursor = cells.index(anchor, cursor) + 1
        return True
    except (TypeError, ValueError, IndexError):
        return False


def describe_route(route: RouteResult) -> dict[str, object]:
    return {
        "model": "TMBR-1",
        "topology": "3x3x3 finite graph with reversible X-seam reflection",
        "steps": route.steps,
        "seam_crossings": route.crossings,
        "start": list(route.cells[0]),
        "end": list(route.cells[-1]),
        "anchors": [list(a) for a in route.anchors],
        "states": [{"cell": list(cell), "parity": parity} for cell, parity in route.states],
        "verification_status": "not_verified_by_this_summary_function",
        "limitations": [
            "experimental discrete routing model, not a physical topology simulation",
            "no cryptographic authority or security guarantee",
            "shortest path is guaranteed only for this unweighted finite graph",
        ],
    }

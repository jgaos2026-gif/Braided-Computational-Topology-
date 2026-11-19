"""Reproduce the TMBR-1 route-length comparison against a plain 3x3x3 grid."""
from itertools import product
from statistics import mean
from bct_computer.triaxial import compute_route


def main() -> None:
    cells = tuple(product(range(3), repeat=3))
    tmbr_lengths = []
    grid_lengths = []
    for start in cells:
        for end in cells:
            tmbr_lengths.append(compute_route(start, end).steps)
            grid_lengths.append(sum(abs(start[i] - end[i]) for i in range(3)))

    shorter = sum(a < b for a, b in zip(tmbr_lengths, grid_lengths))
    equal = sum(a == b for a, b in zip(tmbr_lengths, grid_lengths))
    longer = sum(a > b for a, b in zip(tmbr_lengths, grid_lengths))
    print({
        "endpoint_pairs": len(tmbr_lengths),
        "tmbr_mean_route_steps": round(mean(tmbr_lengths), 4),
        "plain_grid_mean_route_steps": round(mean(grid_lengths), 4),
        "tmbr_shorter_pairs": shorter,
        "equal_pairs": equal,
        "tmbr_longer_pairs": longer,
        "tmbr_max_steps": max(tmbr_lengths),
        "plain_grid_max_steps": max(grid_lengths),
    })


if __name__ == "__main__":
    main()

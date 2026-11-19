import unittest

from bct_computer.triaxial import compute_route, verify_route


class TriaxialRouterTests(unittest.TestCase):
    def test_route_is_found_and_independently_validates(self):
        route = compute_route((0, 0, 0), (2, 2, 2))
        self.assertTrue(verify_route(route, start=(0, 0, 0), end=(2, 2, 2)))
        self.assertEqual(route.cells[0], (0, 0, 0))
        self.assertEqual(route.cells[-1], (2, 2, 2))

    def test_x_seam_reflects_y_and_flips_parity(self):
        route = compute_route((2, 0, 1), (0, 2, 1), end_parity=1)
        self.assertEqual(route.states[1], ((0, 2, 1), 1))
        self.assertEqual(route.crossings, 1)

    def test_reverse_traversal_can_return_to_original_state(self):
        forward = compute_route((2, 0, 1), (0, 2, 1), end_parity=1)
        backward = compute_route((0, 2, 1), (2, 0, 1), start_parity=1, end_parity=0)
        self.assertEqual(backward.states, tuple(reversed(forward.states)))

    def test_ordered_anchor_is_included(self):
        route = compute_route((0, 0, 0), (2, 2, 2), anchors=((1, 1, 1),))
        self.assertIn((1, 1, 1), route.cells)
        self.assertTrue(verify_route(route, start=(0, 0, 0), end=(2, 2, 2)))

    def test_blocked_logic_knot_is_never_entered(self):
        blocked = ((1, 1, 1),)
        route = compute_route((0, 0, 0), (2, 2, 2), blocked_cells=blocked)
        self.assertNotIn((1, 1, 1), route.cells)
        self.assertTrue(verify_route(route, start=(0, 0, 0), end=(2, 2, 2), blocked_cells=blocked))

    def test_blocked_required_anchor_is_rejected(self):
        with self.assertRaises(ValueError):
            compute_route((0, 0, 0), (2, 2, 2), anchors=((1, 1, 1),), blocked_cells=((1, 1, 1),))

    def test_invalid_coordinate_and_parity_rejected(self):
        with self.assertRaises(ValueError):
            compute_route((0, 0, 3), (2, 2, 2))
        with self.assertRaises(ValueError):
            compute_route((0, 0, 0), (2, 2, 2), start_parity=True)

    def test_verifier_rejects_reversed_anchor_order(self):
        route = compute_route((0, 0, 0), (2, 2, 2), anchors=((0, 1, 0), (2, 1, 2)))
        altered = type(route)(route.states, ((2, 1, 2), (0, 1, 0)))
        self.assertFalse(verify_route(altered, start=(0, 0, 0), end=(2, 2, 2)))

    def test_every_seam_edge_is_reversible(self):
        for y in range(3):
            for z in range(3):
                for parity in (0, 1):
                    forward = compute_route((2, y, z), (0, 2 - y, z),
                                            start_parity=parity, end_parity=1 - parity)
                    backward = compute_route((0, 2 - y, z), (2, y, z),
                                             start_parity=1 - parity, end_parity=parity)
                    self.assertEqual(backward.states, tuple(reversed(forward.states)))

    def test_all_729_endpoint_pairs_produce_valid_routes(self):
        from itertools import product
        cells = tuple(product(range(3), repeat=3))
        for start in cells:
            for end in cells:
                route = compute_route(start, end)
                self.assertTrue(verify_route(route, start=start, end=end))

    def test_non_sequence_and_boolean_coordinates_rejected(self):
        with self.assertRaises(ValueError):
            compute_route(7, (2, 2, 2))
        with self.assertRaises(ValueError):
            compute_route((False, 0, 0), (2, 2, 2))

    def test_verifier_rejects_modified_path(self):
        route = compute_route((0, 0, 0), (2, 2, 2))
        altered = type(route)(route.states[:-1], route.anchors)
        self.assertFalse(verify_route(altered, start=(0, 0, 0), end=(2, 2, 2)))


if __name__ == "__main__":
    unittest.main()

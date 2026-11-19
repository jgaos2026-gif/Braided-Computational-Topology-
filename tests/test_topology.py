import unittest
from bct_computer.topology import BraidWord, SheetComplex, verify_artin_relations

D1 = "1" * 64
D2 = "2" * 64


class BraidTests(unittest.TestCase):
    def test_artin_relations_for_2_through_8_strands(self):
        for n in range(2, 9):
            with self.subTest(strands=n):
                self.assertTrue(verify_artin_relations(n)["valid"])

    def test_inverse_pair_is_identity_action(self):
        self.assertEqual(BraidWord(3, ((1, 1), (1, -1))).action_encoding(),
                         [[1], [2], [3]])

    def test_artin_braid_relation_same_action(self):
        a = BraidWord(3, ((1, 1), (2, 1), (1, 1)))
        b = BraidWord(3, ((2, 1), (1, 1), (2, 1)))
        self.assertEqual(a.action_encoding(), b.action_encoding())

    def test_distant_generators_commute(self):
        a = BraidWord(4, ((1, 1), (3, 1)))
        b = BraidWord(4, ((3, 1), (1, 1)))
        self.assertEqual(a.action_encoding(), b.action_encoding())

    def test_pure_braid_not_collapsed_to_permutation(self):
        identity = BraidWord(3, ())
        pure = BraidWord(3, ((1, 1), (1, 1)))
        self.assertNotEqual(identity.action_encoding(), pure.action_encoding())

    def test_invalid_generator_rejected(self):
        with self.assertRaises(ValueError):
            BraidWord(3, ((3, 1),))

    def test_invalid_sign_rejected(self):
        with self.assertRaises(ValueError):
            BraidWord(3, ((1, 0),))

    def test_float_sign_rejected(self):
        with self.assertRaisesRegex(ValueError, "integer"):
            BraidWord(3, ((1, 1.0),))

    def test_boolean_sign_rejected(self):
        with self.assertRaises(ValueError):
            BraidWord(3, ((1, True),))

    def test_non_string_event_key_rejected(self):
        with self.assertRaisesRegex(ValueError, "keys must be strings"):
            BraidWord(2, ()).eth([{1: "numeric key"}])

    def test_ambiguous_json_key_collision_rejected(self):
        with self.assertRaisesRegex(ValueError, "keys must be strings"):
            BraidWord(2, ()).eth([{1: "a", "1": "b"}])

    def test_float_event_value_rejected(self):
        with self.assertRaisesRegex(ValueError, "floating-point"):
            BraidWord(2, ()).eth([{"measurement": 1.25}])

    def test_non_mapping_event_rejected(self):
        with self.assertRaisesRegex(ValueError, "each event must be a mapping"):
            BraidWord(2, ()).eth(["not-an-event-object"])

    def test_unsafe_integer_event_value_rejected(self):
        with self.assertRaisesRegex(ValueError, "portable exact range"):
            BraidWord(2, ()).eth([{"counter": 9_007_199_254_740_992}])

    def test_crossing_budget_rejected(self):
        with self.assertRaisesRegex(ValueError, "crossing budget"):
            BraidWord(2, tuple((1, 1) for _ in range(4097)))

    def test_strand_budget_rejected(self):
        with self.assertRaisesRegex(ValueError, "strands"):
            BraidWord(65, ())

    def test_action_expansion_budget_rejected(self):
        word = BraidWord(3, ((1, 1), (2, -1)) * 50)
        with self.assertRaisesRegex(ValueError, "expansion budget"):
            word.action()

    def test_tes_ignores_equivalent_word_spelling(self):
        a = BraidWord(3, ((1, 1), (2, 1), (1, 1)))
        b = BraidWord(3, ((2, 1), (1, 1), (2, 1)))
        self.assertEqual(a.tes(D1, D2), b.tes(D1, D2))

    def test_tes_binds_state_and_policy(self):
        word = BraidWord(3, ((1, 1),))
        self.assertNotEqual(word.tes(D1, D2), word.tes(D2, D2))
        self.assertNotEqual(word.tes(D1, D2), word.tes(D1, D1))

    def test_eth_preserves_exact_order(self):
        word = BraidWord(3, ((1, 1),))
        self.assertNotEqual(word.eth([{"event": "A"}, {"event": "B"}]),
                            word.eth([{"event": "B"}, {"event": "A"}]))

    def test_nonfinite_json_rejected(self):
        with self.assertRaises(ValueError):
            BraidWord(2, ()).eth([{"bad": float("nan")}])


class SheetTests(unittest.TestCase):
    def test_generates_closed_higher_order_sheet(self):
        sheet = SheetComplex.from_maximal_simplices(
            [("data", "policy", "evidence", "state")])
        self.assertEqual(sheet.dimension, 3)
        self.assertEqual(len(sheet.vertices), 4)
        self.assertEqual(sheet.summary()["simplex_counts_by_dimension"],
                         {"0": 4, "1": 6, "2": 4, "3": 1})

    def test_order_independent_canonical_digest(self):
        a = SheetComplex.from_maximal_simplices([("a", "b", "c")])
        b = SheetComplex.from_maximal_simplices([("c", "a", "b")])
        self.assertEqual(a.digest(), b.digest())

    def test_missing_face_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing face"):
            SheetComplex((("a",), ("b",), ("c",), ("a", "b", "c")))

    def test_duplicate_vertex_rejected(self):
        with self.assertRaises(ValueError):
            SheetComplex.from_maximal_simplices([("a", "a")])

    def test_dimension_cap_rejected(self):
        with self.assertRaises(ValueError):
            SheetComplex.from_maximal_simplices([tuple("abcdefghij")])

    def test_simplex_budget_rejected(self):
        with self.assertRaises(ValueError):
            SheetComplex.from_maximal_simplices(
                [("a", "b", "c", "d")], max_simplices=3)

    def test_invalid_dimension_budget_rejected(self):
        with self.assertRaises(ValueError):
            SheetComplex((), max_dimension=9)

    def test_unbounded_simplex_budget_rejected(self):
        with self.assertRaises(ValueError):
            SheetComplex((), max_simplices=100_001)

    def test_factory_rejects_unbounded_budget_before_expansion(self):
        with self.assertRaises(ValueError):
            SheetComplex.from_maximal_simplices([], max_simplices=10**12)

    def test_factory_rejects_unbounded_dimension_before_expansion(self):
        with self.assertRaises(ValueError):
            SheetComplex.from_maximal_simplices([], max_dimension=10**12)

    def test_duplicate_simplex_rejected(self):
        with self.assertRaises(ValueError):
            SheetComplex((("a",), ("a",)))

    def test_string_is_not_accepted_as_maximal_simplex(self):
        with self.assertRaisesRegex(ValueError, "tuple or list"):
            SheetComplex.from_maximal_simplices(["abc"])

    def test_duplicate_maximal_input_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "input budget"):
            SheetComplex.from_maximal_simplices(
                [("a",), ("a",)], max_simplices=1)


if __name__ == "__main__":
    unittest.main()

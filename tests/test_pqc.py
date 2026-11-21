import unittest
from bct_computer.pqc import (
    SIGNATURE_SUITE, canonical_bytes, decapsulate, encapsulate,
    generate_kem_keypair, generate_signing_keypair, self_test, sign_payload, verify_payload,
)

class PostQuantumBoundaryTests(unittest.TestCase):
    def test_hybrid_signature_round_trip_and_tamper_rejection(self):
        private, public = generate_signing_keypair()
        payload = {"record": "checkpoint", "sequence": 7}
        signature = sign_payload(payload, private)
        self.assertEqual(signature["suite"], SIGNATURE_SUITE)
        self.assertTrue(verify_payload(payload, signature, public))
        self.assertFalse(verify_payload({**payload, "sequence": 8}, signature, public))

    def test_signature_downgrade_is_rejected(self):
        private, public = generate_signing_keypair()
        signature = sign_payload({"x": 1}, private)
        signature["suite"] = "ED25519-ONLY"
        with self.assertRaises(ValueError):
            verify_payload({"x": 1}, signature, public)

    def test_missing_pq_signature_is_rejected(self):
        private, public = generate_signing_keypair()
        signature = sign_payload({"x": 1}, private)
        del signature["mldsa65"]
        with self.assertRaises(KeyError):
            verify_payload({"x": 1}, signature, public)

    def test_mlkem_round_trip(self):
        private, public = generate_kem_keypair()
        encapsulated = encapsulate(public)
        import base64
        self.assertEqual(decapsulate(encapsulated, private), base64.b64decode(encapsulated["shared_secret"]))

    def test_kem_downgrade_is_rejected(self):
        private, public = generate_kem_keypair()
        encapsulated = encapsulate(public)
        encapsulated["suite"] = "CLASSICAL-KEM"
        with self.assertRaises(ValueError):
            decapsulate(encapsulated, private)

    def test_canonical_json_is_stable(self):
        self.assertEqual(canonical_bytes({"b": 2, "a": 1}), canonical_bytes({"a": 1, "b": 2}))

    def test_full_ephemeral_self_test(self):
        result = self_test()
        self.assertTrue(result["passed"], result)

if __name__ == "__main__":
    unittest.main()

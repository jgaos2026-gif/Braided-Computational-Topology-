"""Post-quantum cryptography boundary for BCT Computer.

Uses NIST FIPS 204 ML-DSA-65 signatures and FIPS 203 ML-KEM-768 key
encapsulation through the maintained cryptography package.

This module deliberately does not persist private keys. Production key custody,
rotation, revocation, HSM/TPM integration, protocol negotiation, and external
identity binding require deployment-specific controls.
"""
from __future__ import annotations
import base64
import json
import os
from typing import Any
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey
from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey, MLKEM768PublicKey

SIGNATURE_SUITE = "BCT-HYBRID-ED25519-MLDSA65-v1"
KEM_SUITE = "BCT-MLKEM768-v1"
SIGNATURE_CONTEXT = b"JGA-BCT-EVIDENCE-V1"
POLICY_VERSION = 1

def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")

def _unb64(value: str) -> bytes:
    if not isinstance(value, str):
        raise TypeError("encoded cryptographic value must be a string")
    return base64.b64decode(value.encode("ascii"), validate=True)

def canonical_bytes(payload: dict[str, Any]) -> bytes:
    if not isinstance(payload, dict):
        raise TypeError("signed payload must be a JSON object")
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

def generate_signing_keypair() -> tuple[dict[str, str], dict[str, str]]:
    pq_private = MLDSA65PrivateKey.generate()
    classical_private = Ed25519PrivateKey.generate()
    return (
        {"suite": SIGNATURE_SUITE, "mldsa65_seed": _b64(pq_private.private_bytes_raw()), "ed25519_seed": _b64(classical_private.private_bytes_raw())},
        {"suite": SIGNATURE_SUITE, "mldsa65_public": _b64(pq_private.public_key().public_bytes_raw()), "ed25519_public": _b64(classical_private.public_key().public_bytes_raw())},
    )

def sign_payload(payload: dict[str, Any], private_bundle: dict[str, str]) -> dict[str, str]:
    if private_bundle.get("suite") != SIGNATURE_SUITE:
        raise ValueError("unsupported or downgraded signature suite")
    message = canonical_bytes(payload)
    pq_private = MLDSA65PrivateKey.from_seed_bytes(_unb64(private_bundle["mldsa65_seed"]))
    classical_private = Ed25519PrivateKey.from_private_bytes(_unb64(private_bundle["ed25519_seed"]))
    return {
        "suite": SIGNATURE_SUITE, "policy_version": str(POLICY_VERSION),
        "mldsa65": _b64(pq_private.sign(message, SIGNATURE_CONTEXT)),
        "ed25519": _b64(classical_private.sign(message)),
    }

def verify_payload(payload: dict[str, Any], signature_bundle: dict[str, str], public_bundle: dict[str, str]) -> bool:
    if signature_bundle.get("suite") != SIGNATURE_SUITE or public_bundle.get("suite") != SIGNATURE_SUITE:
        raise ValueError("signature suite mismatch or downgrade attempt")
    if signature_bundle.get("policy_version") != str(POLICY_VERSION):
        raise ValueError("unsupported signature policy version")
    message = canonical_bytes(payload)
    pq_public = MLDSA65PublicKey.from_public_bytes(_unb64(public_bundle["mldsa65_public"]))
    classical_public = Ed25519PublicKey.from_public_bytes(_unb64(public_bundle["ed25519_public"]))
    try:
        pq_public.verify(_unb64(signature_bundle["mldsa65"]), message, SIGNATURE_CONTEXT)
        classical_public.verify(_unb64(signature_bundle["ed25519"]), message)
    except InvalidSignature:
        return False
    return True

def generate_kem_keypair() -> tuple[dict[str, str], dict[str, str]]:
    private = MLKEM768PrivateKey.generate()
    return (
        {"suite": KEM_SUITE, "mlkem768_seed": _b64(private.private_bytes_raw())},
        {"suite": KEM_SUITE, "mlkem768_public": _b64(private.public_key().public_bytes_raw())},
    )

def encapsulate(public_bundle: dict[str, str]) -> tuple[dict[str, str], bytes]:
    if public_bundle.get("suite") != KEM_SUITE:
        raise ValueError("unsupported or downgraded KEM suite")
    public = MLKEM768PublicKey.from_public_bytes(_unb64(public_bundle["mlkem768_public"]))
    secret, ciphertext = public.encapsulate()
    return {"suite": KEM_SUITE, "ciphertext": _b64(ciphertext)}, secret

def decapsulate(encapsulation: dict[str, str], private_bundle: dict[str, str]) -> bytes:
    if encapsulation.get("suite") != KEM_SUITE or private_bundle.get("suite") != KEM_SUITE:
        raise ValueError("KEM suite mismatch or downgrade attempt")
    private = MLKEM768PrivateKey.from_seed_bytes(_unb64(private_bundle["mlkem768_seed"]))
    return private.decapsulate(_unb64(encapsulation["ciphertext"]))

def _derive_aead_key(shared_secret: bytes, salt: bytes, aad: bytes) -> bytes:
    if len(shared_secret) != 32 or len(salt) != 32:
        raise ValueError("unexpected ML-KEM shared-secret or HKDF salt length")
    info = b"JGA-BCT-MLKEM768-AES256GCM-v1\\0" + aad
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=info).derive(shared_secret)


def seal_for_recipient(public_bundle: dict[str, str], plaintext: bytes, aad: bytes = b"") -> dict[str, str]:
    """Encrypt bytes to an ML-KEM-768 recipient using HKDF-SHA256 and AES-256-GCM.

    This provides recipient confidentiality/integrity, not sender identity.
    Sign the canonical envelope separately with sign_payload when sender
    authentication and anti-tamper provenance are required.
    """
    if not isinstance(plaintext, bytes) or not isinstance(aad, bytes):
        raise TypeError("plaintext and associated data must be bytes")
    encapsulation, secret = encapsulate(public_bundle)
    salt, nonce = os.urandom(32), os.urandom(12)
    key = _derive_aead_key(secret, salt, aad)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad)
    return {
        "suite": "BCT-MLKEM768-HKDF-SHA256-AES256GCM-v1",
        "kem": encapsulation["suite"],
        "kem_ciphertext": encapsulation["ciphertext"],
        "kdf": "HKDF-SHA256",
        "aead": "AES-256-GCM",
        "salt": _b64(salt),
        "nonce": _b64(nonce),
        "ciphertext": _b64(ciphertext),
    }


def open_envelope(private_bundle: dict[str, str], envelope: dict[str, str], aad: bytes = b"") -> bytes:
    """Decrypt and authenticate an ML-KEM-768 envelope; reject all suite downgrades."""
    if envelope.get("suite") != "BCT-MLKEM768-HKDF-SHA256-AES256GCM-v1":
        raise ValueError("envelope suite mismatch or downgrade attempt")
    if envelope.get("kem") != KEM_SUITE or envelope.get("kdf") != "HKDF-SHA256" or envelope.get("aead") != "AES-256-GCM":
        raise ValueError("envelope cryptographic component mismatch")
    encapsulation = {"suite": envelope["kem"], "ciphertext": envelope["kem_ciphertext"]}
    secret = decapsulate(encapsulation, private_bundle)
    key = _derive_aead_key(secret, _unb64(envelope["salt"]), aad)
    return AESGCM(key).decrypt(_unb64(envelope["nonce"]), _unb64(envelope["ciphertext"]), aad)


def self_test() -> dict[str, Any]:
    private_sign, public_sign = generate_signing_keypair()
    payload = {"component": "BCT", "test": "PQC_SELF_TEST", "version": 1}
    signature = sign_payload(payload, private_sign)
    signature_ok = verify_payload(payload, signature, public_sign)
    tamper_rejected = not verify_payload({**payload, "test": "ALTERED"}, signature, public_sign)
    private_kem, public_kem = generate_kem_keypair()
    encapsulated, original_secret = encapsulate(public_kem)
    recovered = decapsulate(encapsulated, private_kem)
    kem_ok = recovered == original_secret
    envelope = seal_for_recipient(public_kem, b"BCT quantum-readiness test payload", b"self-test")
    envelope_round_trip = open_envelope(private_kem, envelope, b"self-test") == b"BCT quantum-readiness test payload"
    return {
        "policy_version": POLICY_VERSION, "signature_suite": SIGNATURE_SUITE, "kem_suite": KEM_SUITE,
        "signature_round_trip": signature_ok, "tampered_payload_rejected": tamper_rejected,
        "kem_round_trip": kem_ok, "aead_envelope_round_trip": envelope_round_trip, "passed": signature_ok and tamper_rejected and kem_ok and envelope_round_trip,
        "private_keys_persisted": False,
        "scope": "ephemeral primitive self-test; not a penetration test or FIPS module validation",
    }

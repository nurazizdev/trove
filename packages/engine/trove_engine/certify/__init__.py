"""Certificates: a signed, verifiable statement that task(s) with given content hashes were audited
by engine version Y with attack suite Z on date D, with result R, and an explicit scope.

Signing is Ed25519. The payload is canonical JSON; the signature covers exactly those bytes. A
development key pair is generated on first use into TROVE_HOME/keys and never committed. The public
key is published at /.well-known/trove-keys.json so anyone can verify a certificate without trusting
Trove's servers. A certificate never certifies more than what was tested: runs that used the local
sandbox or skipped attack classes are labelled with that limited scope.
"""

from __future__ import annotations

from trove_engine.certify.sign import (
    CertificatePayload,
    build_payload,
    generate_keypair,
    load_or_create_dev_key,
    public_key_jwk,
    sign_payload,
    verify_certificate,
)

__all__ = [
    "CertificatePayload",
    "build_payload",
    "generate_keypair",
    "load_or_create_dev_key",
    "public_key_jwk",
    "sign_payload",
    "verify_certificate",
]

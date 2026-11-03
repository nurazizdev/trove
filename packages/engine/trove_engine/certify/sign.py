"""Ed25519 certificate signing and verification."""

from __future__ import annotations

import base64
import contextlib
import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from trove_engine.version import ATTACK_SUITE_VERSION, ENGINE_VERSION

CERT_VERSION = "1"


@dataclass
class CertificatePayload:
    """Exactly what a certificate attests. Signed as canonical JSON."""

    public_id: str
    issued_at: str
    expires_at: str
    engine_version: str
    attack_suite_version: str
    budget_preset: str
    sandbox_provider: str
    sandbox_secure: bool
    models: dict[str, str]
    tasks: list[dict[str, str]]  # [{task_id, content_hash}]
    result: dict[str, Any]  # summary: tasks, share_critical_or_high, median_kill_rate, verdicts
    scope: dict[str, Any]  # tested / not_tested
    cert_version: str = CERT_VERSION
    key_id: str = "dev"

    def to_dict(self) -> dict[str, Any]:
        return {
            "cert_version": self.cert_version,
            "public_id": self.public_id,
            "key_id": self.key_id,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "engine_version": self.engine_version,
            "attack_suite_version": self.attack_suite_version,
            "budget_preset": self.budget_preset,
            "sandbox_provider": self.sandbox_provider,
            "sandbox_secure": self.sandbox_secure,
            "models": self.models,
            "tasks": self.tasks,
            "result": self.result,
            "scope": self.scope,
        }


def _jcs_numbers(value: Any) -> Any:
    """Normalize numbers so the canonical form is reproducible across languages (ECMAScript number
    formatting, as in RFC 8785 JCS): an integral float like 1.0 serializes as 1, matching
    JSON.stringify in the JS verifier. Non-integral floats (e.g. 0.75) already match."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {k: _jcs_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jcs_numbers(v) for v in value]
    return value


def canonical_bytes(payload: dict[str, Any]) -> bytes:
    """Canonical JSON used for signing: sorted keys, compact separators, UTF-8, JCS-style numbers so
    a JS verifier reproduces the exact bytes."""
    return json.dumps(
        _jcs_numbers(payload), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def generate_keypair() -> tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    private = Ed25519PrivateKey.generate()
    return private, private.public_key()


def private_key_to_pem(key: Ed25519PrivateKey) -> bytes:
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


def load_private_key_pem(pem: bytes) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(pem, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("not an Ed25519 private key")
    return key


def load_or_create_dev_key(home: Path | None = None) -> tuple[Ed25519PrivateKey, str]:
    """Load the signing key from TROVE_CERT_SIGNING_KEY (base64 PKCS#8 PEM) if set, otherwise load or
    generate a development key under TROVE_HOME/keys (never committed). Returns (key, key_id)."""
    env_key = os.environ.get("TROVE_CERT_SIGNING_KEY", "").strip()
    key_id = os.environ.get("TROVE_CERT_KEY_ID", "").strip() or "dev"
    if env_key:
        pem = base64.b64decode(env_key)
        return load_private_key_pem(pem), key_id
    base = home or Path(os.environ.get("TROVE_HOME", "").strip() or (Path.home() / ".trove"))
    key_dir = base / "keys"
    key_dir.mkdir(parents=True, exist_ok=True)
    key_path = key_dir / "ed25519.private.pem"
    if key_path.is_file():
        return load_private_key_pem(key_path.read_bytes()), key_id
    private, _ = generate_keypair()
    key_path.write_bytes(private_key_to_pem(private))
    with contextlib.suppress(OSError):
        os.chmod(key_path, 0o600)
    (key_dir / "ed25519.public.pem").write_bytes(
        private.public_key().public_bytes(
            encoding=serialization.Encoding.PEM, format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    return private, key_id


def public_key_raw(public: Ed25519PublicKey) -> bytes:
    return public.public_bytes(encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)


def public_key_jwk(public: Ed25519PublicKey, key_id: str = "dev") -> dict[str, Any]:
    """JWK for /.well-known/trove-keys.json (OKP / Ed25519)."""
    return {"kty": "OKP", "crv": "Ed25519", "x": _b64(public_key_raw(public)), "kid": key_id, "use": "sig"}


def public_key_from_jwk(jwk: dict[str, Any]) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(_b64d(jwk["x"]))


@dataclass
class SignedCertificate:
    payload: dict[str, Any]
    signature: str  # base64url of the Ed25519 signature over canonical_bytes(payload)
    public_jwk: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"payload": self.payload, "signature": self.signature, "public_key": self.public_jwk}


def sign_payload(payload: CertificatePayload, private: Ed25519PrivateKey) -> SignedCertificate:
    data = canonical_bytes(payload.to_dict())
    signature = private.sign(data)
    return SignedCertificate(
        payload=payload.to_dict(),
        signature=_b64(signature),
        public_jwk=public_key_jwk(private.public_key(), payload.key_id),
    )


def verify_certificate(cert: dict[str, Any], public: Ed25519PublicKey | None = None) -> tuple[bool, str]:
    """Verify a certificate's signature and expiry. If `public` is None, use the key embedded in the
    certificate (self-describing); a verifier that trusts a published key should pass it explicitly.
    Returns (valid, reason)."""
    try:
        payload = cert["payload"]
        signature = _b64d(cert["signature"])
    except (KeyError, TypeError, ValueError):
        return False, "malformed certificate"
    key = public
    if key is None:
        pk = cert.get("public_key")
        if not pk:
            return False, "no public key to verify against"
        try:
            key = public_key_from_jwk(pk)
        except (KeyError, ValueError):
            return False, "malformed public key"
    try:
        key.verify(signature, canonical_bytes(payload))
    except Exception:
        return False, "signature does not verify"
    expires = payload.get("expires_at")
    if expires:
        try:
            if datetime.now(UTC) > datetime.fromisoformat(expires):
                return False, "certificate has expired"
        except ValueError:
            return False, "invalid expiry date"
    return True, "valid"


def build_payload(
    *,
    public_id: str,
    report: dict[str, Any],
    issued_at: datetime,
    validity_days: int = 180,
    key_id: str = "dev",
) -> CertificatePayload:
    """Build a certificate payload from a report. The scope is explicit: what was tested and what
    was not, so a certificate never claims more than the run covered."""
    summary = report.get("summary", {})
    tasks = [{"task_id": t["task_id"], "content_hash": t["content_hash"]} for t in report.get("tasks", [])]
    skipped = report.get("attacks_skipped", [])
    not_tested: list[str] = [f"{s['attack']} ({s['reason']})" for s in skipped]
    # A class skipped on any task (e.g. B cost-capped on some tasks of a multi-task run) must not also
    # appear in `tested` — that would both contradict itself and overstate coverage breadth. Subtract
    # the skipped classes, so a class is listed as tested only where it ran everywhere without a skip.
    skipped_classes = {s["attack"] for s in skipped}
    tested = sorted(set(report.get("attacks_run", [])) - skipped_classes)
    if report.get("llm_provider") == "mock":
        # The deterministic mock is not a real model; its LLM-class runs are not real coverage, so
        # a certificate must not list them as tested.
        for cls in ("llm", "tamper"):
            if cls in tested:
                tested.remove(cls)
                not_tested.append(f"{cls} (exercised with the deterministic mock, not a real model)")
    if not report.get("sandbox_secure", False):
        not_tested.append("sandbox isolation (ran in local mode, not a security boundary)")
    scope = {
        "tested": tested,
        "not_tested": not_tested,
        "preset": report.get("budget_preset"),
    }
    result = {
        "tasks": summary.get("tasks"),
        "share_critical_or_high": summary.get("share_critical_or_high"),
        "median_kill_rate": summary.get("kill_rate", {}).get("median"),
        "verdicts": summary.get("verdicts", {}),
    }
    return CertificatePayload(
        public_id=public_id,
        issued_at=issued_at.astimezone(UTC).isoformat(),
        expires_at=(issued_at.astimezone(UTC) + timedelta(days=validity_days)).isoformat(),
        engine_version=report.get("engine_version", ENGINE_VERSION),
        attack_suite_version=report.get("attack_suite_version", ATTACK_SUITE_VERSION),
        budget_preset=report.get("budget_preset", "standard"),
        sandbox_provider=report.get("sandbox_provider", "local"),
        sandbox_secure=bool(report.get("sandbox_secure", False)),
        models=report.get("models", {}),
        tasks=tasks,
        result=result,
        scope=scope,
        key_id=key_id,
    )

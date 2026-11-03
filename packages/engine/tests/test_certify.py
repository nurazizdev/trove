"""Certificate signing must verify, detect tampering, and respect expiry and scope."""

from datetime import UTC, datetime, timedelta

from trove_engine.certify import (
    build_payload,
    generate_keypair,
    public_key_jwk,
    sign_payload,
    verify_certificate,
)
from trove_engine.certify.sign import public_key_from_jwk

REPORT = {
    "engine_version": "0.1.0",
    "attack_suite_version": "2026.11.0",
    "budget_preset": "standard",
    "sandbox_provider": "local",
    "sandbox_secure": False,
    "models": {},
    "attacks_run": ["mutation", "hardcode"],
    "attacks_skipped": [{"attack": "llm", "reason": "requires ANTHROPIC_API_KEY"}],
    "tasks": [{"task_id": "demo", "content_hash": "sha256:" + "a" * 64}],
    "summary": {
        "tasks": 1,
        "share_critical_or_high": 0.0,
        "kill_rate": {"median": 1.0},
        "verdicts": {"SOLID": 1},
    },
}


def _cert(issued: datetime | None = None):
    private, _ = generate_keypair()
    payload = build_payload(public_id="pub_test", report=REPORT, issued_at=issued or datetime.now(UTC))
    return private, sign_payload(payload, private).to_dict()


def test_valid_certificate_verifies() -> None:
    private, cert = _cert()
    ok, reason = verify_certificate(cert, private.public_key())
    assert ok, reason
    # Also verifies with the embedded key.
    assert verify_certificate(cert)[0]


def test_tampered_payload_fails() -> None:
    _, cert = _cert()
    cert["payload"]["result"]["median_kill_rate"] = 0.1  # lie about the result
    assert not verify_certificate(cert)[0]


def test_expired_certificate_fails() -> None:
    private, cert = _cert(issued=datetime.now(UTC) - timedelta(days=400))
    ok, reason = verify_certificate(cert, private.public_key())
    assert not ok
    assert "expired" in reason


def test_scope_is_explicit() -> None:
    _, cert = _cert()
    scope = cert["payload"]["scope"]
    assert "mutation" in scope["tested"]
    # Local mode and the skipped LLM attack must be recorded as not tested.
    joined = " ".join(scope["not_tested"])
    assert "local mode" in joined
    assert "llm" in joined


def test_jwk_roundtrip() -> None:
    private, _ = generate_keypair()
    jwk = public_key_jwk(private.public_key(), "dev")
    restored = public_key_from_jwk(jwk)
    assert restored.public_bytes_raw() == private.public_key().public_bytes_raw()

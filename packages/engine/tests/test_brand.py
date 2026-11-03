"""The engine's brand constants must match the web app's source of truth."""

import json
from pathlib import Path

from trove_engine import brand

BRAND_JSON = Path(__file__).resolve().parents[2] / "brand" / "brand.json"


def test_brand_matches_shared_json() -> None:
    shared = json.loads(BRAND_JSON.read_text(encoding="utf-8"))
    assert shared["productName"] == brand.PRODUCT_NAME
    assert shared["cliName"] == brand.CLI_NAME
    assert shared["tagline"] == brand.TAGLINE
    assert shared["killRateLabel"] == brand.KILL_RATE_LABEL
    assert shared["contactEmail"] == brand.CONTACT_EMAIL

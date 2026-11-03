"""Version identifiers recorded in every report and certificate."""

from importlib import metadata


def _engine_version() -> str:
    try:
        return metadata.version("trove-integrity")
    except metadata.PackageNotFoundError:  # running from a source tree without installation
        return "0.1.0"


ENGINE_VERSION: str = _engine_version()

# Bump when an attack's candidate generation or verdict semantics change, so certificates
# issued by different suites are never conflated.
ATTACK_SUITE_VERSION = "2026.11.0"

# Version of report.schema.json. Bump the major part for breaking changes.
REPORT_SCHEMA_VERSION = "1.0.0"

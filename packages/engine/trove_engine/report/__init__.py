"""Report building: TaskResult(s) -> the versioned JSON report (report.schema.json), plus
Markdown and HTML renderers."""

from __future__ import annotations

from trove_engine.report.build import build_report, validate_report
from trove_engine.report.markdown import render_markdown

__all__ = ["build_report", "render_markdown", "validate_report"]

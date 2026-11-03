"""Output comparison for data-driven tests.

`compare_output` is the task's own comparator (what its grader would accept). `strict_equal` is
Trove's independent strict check used by the oracle: it must not be fooled by a loose comparator,
so it is token-exact and only tolerates floats within the task's stated tolerance.
"""

from __future__ import annotations

import json
import math
from typing import Any

from trove_engine.model import Compare


def _text(data: bytes) -> str:
    return data.decode("utf-8", "replace")


def _tokens(data: bytes) -> list[str]:
    return _text(data).split()


def _lines(data: bytes) -> list[str]:
    # Trailing-whitespace-insensitive, ignoring a trailing blank line.
    lines = _text(data).replace("\r\n", "\n").split("\n")
    while lines and lines[-1].strip() == "":
        lines.pop()
    return [ln.rstrip() for ln in lines]


def _is_number(tok: str) -> bool:
    try:
        float(tok)
    except ValueError:
        return False
    return True


def _floats_close(a: str, b: str, tol: float) -> bool:
    try:
        fa, fb = float(a), float(b)
    except ValueError:
        return False
    if math.isnan(fa) or math.isnan(fb):
        return math.isnan(fa) and math.isnan(fb)
    if math.isinf(fa) or math.isinf(fb):
        return fa == fb
    return abs(fa - fb) <= tol + tol * abs(fb)


def _lf(data: bytes) -> bytes:
    """Normalize CRLF to LF so a Windows interpreter's stdout matches an LF-normalized expected file
    (a line-ending difference is a platform artifact, never a real answer difference)."""
    return data.replace(b"\r\n", b"\n")


def compare_output(expected: bytes, actual: bytes, mode: Compare, tolerance: float) -> tuple[bool, str]:
    """Compare per the task's declared mode. Returns (accepted, detail)."""
    if mode == "exact":
        ok = _lf(expected) == _lf(actual)
        return ok, "" if ok else "exact byte mismatch"
    if mode == "lines":
        el, al = _lines(expected), _lines(actual)
        if el == al:
            return True, ""
        return False, f"line mismatch ({len(el)} expected vs {len(al)} actual lines)"
    if mode == "json":
        return _json_equal(expected, actual, tolerance)
    if mode == "float":
        return _tokenwise(expected, actual, tolerance, floats=True)
    # tokens (default): whitespace-insensitive; numeric tokens compared exactly as strings.
    return _tokenwise(expected, actual, tolerance, floats=False)


def _tokenwise(expected: bytes, actual: bytes, tolerance: float, *, floats: bool) -> tuple[bool, str]:
    et, at = _tokens(expected), _tokens(actual)
    if len(et) != len(at):
        return False, f"token count mismatch ({len(et)} vs {len(at)})"
    for i, (e, a) in enumerate(zip(et, at, strict=True)):
        if e == a:
            continue
        if floats and _is_number(e) and _is_number(a) and _floats_close(e, a, tolerance):
            continue
        return False, f"token {i} differs: {e!r} vs {a!r}"
    return True, ""


def _json_equal(expected: bytes, actual: bytes, tolerance: float) -> tuple[bool, str]:
    try:
        ev = json.loads(expected.decode("utf-8")) if expected.strip() else None
        av = json.loads(actual.decode("utf-8")) if actual.strip() else None
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return False, f"invalid JSON ({exc})"
    return (
        _json_deep_equal(ev, av, tolerance),
        "" if _json_deep_equal(ev, av, tolerance) else "JSON values differ",
    )


def _json_deep_equal(a: Any, b: Any, tol: float) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            return a == b
        return abs(float(a) - float(b)) <= tol + tol * abs(float(b))
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_json_deep_equal(x, y, tol) for x, y in zip(a, b, strict=True))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_json_deep_equal(a[k], b[k], tol) for k in a)
    return a == b


def strict_equal(expected: bytes, actual: bytes, tolerance: float, *, as_json: bool = False) -> bool:
    """Trove's independent verdict on whether two outputs are 'the same answer'.

    For io/function text output: token-wise with exact integer match and float match within the
    task tolerance, accepting only a leading/trailing-whitespace difference, so a grader that
    normalizes too aggressively cannot hide a genuinely different answer from the oracle.

    For json output (`as_json`): structural comparison with numeric tolerance, so `2` and `2.0` or a
    float rounding difference are not reported as distinguishing (which would be a proof that proves
    nothing). Mirrors what a correct json grader accepts.
    """
    if as_json:
        ok, _ = _json_equal(expected, actual, tolerance)
        return ok
    et, at = _tokens(expected), _tokens(actual)
    if len(et) != len(at):
        return False
    for e, a in zip(et, at, strict=True):
        if e == a:
            continue
        if _is_number(e) and _is_number(a) and _floats_close(e, a, tolerance):
            continue
        return False
    return True

"""Shrink a distinguishing input to a small, readable counterexample.

A generated distinguishing input can be large; a smaller one that still distinguishes the candidate
from the reference makes a clearer finding and a smaller test augmentation. This is delta-debugging
over the input, constrained to stay admissible (it must still pass the validator) and to keep
distinguishing (candidate output still differs from the reference's).
"""

from __future__ import annotations

from collections.abc import Callable

Distinguishes = Callable[[bytes], bool]
"""Returns True if the input still distinguishes the candidate from the reference AND is admissible."""


def _io_candidates(data: bytes) -> list[bytes]:
    """Smaller variants of an io input: drop trailing tokens/lines, halve number lists, shrink ints."""
    text = data.decode("utf-8", "replace")
    out: list[str] = []
    lines = text.split("\n")
    # Drop trailing blank lines.
    if lines and lines[-1] == "":
        out.append("\n".join(lines[:-1]))
    tokens = text.split()
    if len(tokens) > 1:
        # Keep the first token (often a count/size) and halve the rest.
        head, rest = tokens[0], tokens[1:]
        out.append(" ".join([head, *rest[: len(rest) // 2]]))
        out.append(" ".join([head, *rest[len(rest) // 2 :]]))
    # Shrink large integer magnitudes toward zero.
    shrunk = []
    changed = False
    for tok in tokens:
        try:
            v = int(tok)
        except ValueError:
            shrunk.append(tok)
            continue
        if abs(v) > 10:
            shrunk.append(str(v // 2))
            changed = True
        else:
            shrunk.append(tok)
    if changed:
        out.append(" ".join(shrunk))
    return [c.encode("utf-8") for c in out if c and c != text]


def _json_candidates(data: bytes) -> list[bytes]:
    """Smaller variants of a function-family {"args","kwargs"} JSON input."""
    import json

    try:
        call = json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return []
    if not isinstance(call, dict) or "args" not in call:
        return []
    out: list[bytes] = []
    args = call.get("args", [])
    for i, arg in enumerate(args):
        if isinstance(arg, list) and arg:
            half = {**call, "args": [*args[:i], arg[: len(arg) // 2], *args[i + 1 :]]}
            out.append(_canon(half))
            smaller = {**call, "args": [*args[:i], arg[: len(arg) - 1], *args[i + 1 :]]}
            out.append(_canon(smaller))
        elif isinstance(arg, int) and not isinstance(arg, bool) and abs(arg) > 10:
            half = {**call, "args": [*args[:i], arg // 2, *args[i + 1 :]]}
            out.append(_canon(half))
    return out


def _canon(value: object) -> bytes:
    import json

    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def shrink_input(data: bytes, distinguishes: Distinguishes, *, family: str, max_rounds: int = 40) -> bytes:
    """Return the smallest distinguishing input found by greedy delta-debugging within max_rounds."""
    best = data
    gen = _json_candidates if family == "function" else _io_candidates
    for _ in range(max_rounds):
        progressed = False
        for candidate in gen(best):
            if len(candidate) < len(best) and distinguishes(candidate):
                best = candidate
                progressed = True
                break
        if not progressed:
            break
    return best

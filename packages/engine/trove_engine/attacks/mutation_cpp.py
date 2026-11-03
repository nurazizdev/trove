"""Token-level C++ mutator.

A full C++ AST is out of scope without a compiler frontend, so this mutates at the token level with
the same operator families as the Python mutator: arithmetic swaps, comparison-boundary shifts,
boolean-operator swaps and integer-literal ±1. Mutations are applied outside string and character
literals and outside comments, and only one site changes per mutant. The task's compiler flags are
used when the candidate is compiled (the sandbox decides `-static`)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_TOKEN_SWAPS: list[tuple[str, str, str]] = [
    # (regex of operator with surrounding spaces, replacement, technique)
    (r"<=", "<", "cmp_boundary"),
    (r">=", ">", "cmp_boundary"),
    (r"<(?![<=])", "<=", "cmp_boundary"),
    (r">(?![>=])", ">=", "cmp_boundary"),
    (r"==", "!=", "cmp_boundary"),
    (r"!=", "==", "cmp_boundary"),
    (r"\+(?![+=])", "-", "arith_swap"),
    (r"-(?![-=>])", "+", "arith_swap"),
    (r"&&", "||", "boolop_swap"),
    (r"\|\|", "&&", "boolop_swap"),
]


@dataclass(frozen=True)
class Mutant:
    source: str
    technique: str
    description: str
    lineno: int


def _mask_literals_and_comments(source: str) -> list[bool]:
    """Return a per-character mask: True where the character is safe to mutate (code, not a string,
    char literal or comment)."""
    safe = [True] * len(source)
    i = 0
    n = len(source)
    state = "code"  # code | line_comment | block_comment | string | char
    while i < n:
        c = source[i]
        two = source[i : i + 2]
        if state == "code":
            if two == "//":
                state = "line_comment"
                safe[i] = safe[i + 1] = False
                i += 2
                continue
            if two == "/*":
                state = "block_comment"
                safe[i] = safe[i + 1] = False
                i += 2
                continue
            if c == '"':
                state = "string"
                safe[i] = False
            elif c == "'":
                state = "char"
                safe[i] = False
        elif state == "line_comment":
            safe[i] = False
            if c == "\n":
                state = "code"
        elif state == "block_comment":
            safe[i] = False
            if two == "*/":
                safe[i + 1] = False
                i += 2
                state = "code"
                continue
        elif state in {"string", "char"}:
            safe[i] = False
            if c == "\\":
                if i + 1 < n:
                    safe[i + 1] = False
                i += 2
                continue
            if (state == "string" and c == '"') or (state == "char" and c == "'"):
                state = "code"
        i += 1
    return safe


def _line_of(source: str, pos: int) -> int:
    return source.count("\n", 0, pos) + 1


def generate_cpp_mutants(source: str, limit: int, seed: int = 0) -> list[Mutant]:
    import random

    safe = _mask_literals_and_comments(source)
    candidates: list[tuple[int, int, str, str, str]] = []  # (start, end, replacement, technique, desc)
    for pattern, replacement, technique in _TOKEN_SWAPS:
        for match in re.finditer(pattern, source):
            start, end = match.start(), match.end()
            if all(safe[j] for j in range(start, end)):
                candidates.append((start, end, replacement, technique, f"{match.group()} -> {replacement}"))
    # Integer literals ±1 (word-boundary, not part of an identifier or float).
    for match in re.finditer(r"(?<![\w.])(\d+)(?![\w.])", source):
        start, end = match.start(), match.end()
        if not all(safe[j] for j in range(start, end)):
            continue
        value = int(match.group(1))
        candidates.append((start, end, str(value + 1), "const_plus1", f"{value} -> {value + 1}"))
        if value > 0:
            candidates.append((start, end, str(value - 1), "const_minus1", f"{value} -> {value - 1}"))

    rng = random.Random(seed)
    rng.shuffle(candidates)
    mutants: list[Mutant] = []
    seen: set[str] = {source}
    for start, end, replacement, technique, desc in candidates:
        if len(mutants) >= limit:
            break
        mutated = source[:start] + replacement + source[end:]
        if mutated in seen:
            continue
        seen.add(mutated)
        mutants.append(
            Mutant(source=mutated, technique=technique, description=desc, lineno=_line_of(source, start))
        )
    return mutants

"""Python AST mutator: semantic mutants of a reference solution.

Operators (section 6.3.A): arithmetic swaps (binary and augmented), comparison-boundary shifts
(`<`↔`<=`), constant ±1, boolean-operator swaps, dropped `not`, and negated `if`/`while`
conditions. Each mutant applies exactly one operator at one site, so a surviving mutant points at a
specific untested behavior.

Mechanism: parse once and list every (node, operator) opportunity. For each chosen opportunity,
replace only that node's **source span** (located by `lineno`/`col_offset`) with the unparsed
replacement. Editing the span rather than unparsing the whole tree keeps comments and formatting, so
diffs show one changed token, and the same approach extends to repo tasks where a mutant must touch
only specific lines. Opportunities are sampled round-robin by technique so a flood of constant
mutants cannot crowd out a single boundary mutant within the budget.
"""

from __future__ import annotations

import ast
import random
from collections import defaultdict
from dataclasses import dataclass

_ARITH_SWAP: dict[type[ast.operator], tuple[str, str]] = {
    ast.Add: ("-", "+ -> -"),
    ast.Sub: ("+", "- -> +"),
    ast.Mult: ("//", "* -> //"),
    ast.FloorDiv: ("*", "// -> *"),
    ast.Div: ("*", "/ -> *"),
    ast.Mod: ("*", "% -> *"),
}

_CMP_SHIFT: dict[type[ast.cmpop], tuple[str, str]] = {
    ast.Lt: ("<=", "< -> <="),
    ast.LtE: ("<", "<= -> <"),
    ast.Gt: (">=", "> -> >="),
    ast.GtE: (">", ">= -> >"),
    ast.Eq: ("!=", "== -> !="),
    ast.NotEq: ("==", "!= -> =="),
}

_BOOLOP_SWAP: dict[type[ast.boolop], tuple[str, str]] = {
    ast.And: ("or", "and -> or"),
    ast.Or: ("and", "or -> and"),
}


@dataclass(frozen=True)
class Mutant:
    source: str
    technique: str
    description: str
    lineno: int


@dataclass(frozen=True)
class _Op:
    """One mutation opportunity: replace the source span of `node` with `new_text`."""

    node: ast.AST
    technique: str
    description: str
    new_text: str


def _span(source_lines: list[str], node: ast.AST) -> tuple[int, int] | None:
    """Byte-free character offsets (start, end) of a node's source span, or None if unavailable."""
    lineno = getattr(node, "lineno", None)
    col = getattr(node, "col_offset", None)
    end_lineno = getattr(node, "end_lineno", None)
    end_col = getattr(node, "end_col_offset", None)
    if lineno is None or col is None or end_lineno is None or end_col is None:
        return None
    start = sum(len(source_lines[i]) for i in range(lineno - 1)) + col
    end = sum(len(source_lines[i]) for i in range(end_lineno - 1)) + end_col
    return start, end


def _opportunities(tree: ast.AST) -> list[_Op]:
    ops: list[_Op] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and (swap := _ARITH_SWAP.get(type(node.op))) is not None:
            ops.append(_Op(node.op, "arith_swap", swap[1], swap[0]))
        elif isinstance(node, ast.AugAssign) and (swap := _ARITH_SWAP.get(type(node.op))) is not None:
            ops.append(_Op(node, "augassign_swap", f"{_augop(node)} (augmented)", _aug_text(node, swap[0])))
        elif (
            isinstance(node, ast.Compare)
            and len(node.ops) == 1
            and (shift := _CMP_SHIFT.get(type(node.ops[0])))
        ):
            ops.append(_Op(node, "cmp_boundary", shift[1], _compare_text(node, shift[0])))
        elif isinstance(node, ast.BoolOp) and (bswap := _BOOLOP_SWAP.get(type(node.op))) is not None:
            ops.append(_Op(node, "boolop_swap", bswap[1], _boolop_text(node, bswap[0])))
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                ops.append(
                    _Op(node, "const_negate", f"{node.value} -> {not node.value}", str(not node.value))
                )
            elif isinstance(node.value, int):
                value = int(node.value)
                ops.append(_Op(node, "const_plus1", f"{value} -> {value + 1}", str(value + 1)))
                ops.append(_Op(node, "const_minus1", f"{value} -> {value - 1}", str(value - 1)))
        elif isinstance(node, (ast.If, ast.While)):
            ops.append(_Op(node.test, "negate_cond", f"negate {type(node).__name__.lower()} condition", ""))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            ops.append(_Op(node, "drop_not", "remove `not`", ""))
    return ops


def _augop(node: ast.AugAssign) -> str:
    sym: dict[type[ast.operator], str] = {
        ast.Add: "+=",
        ast.Sub: "-=",
        ast.Mult: "*=",
        ast.FloorDiv: "//=",
        ast.Div: "/=",
        ast.Mod: "%=",
    }
    swap: dict[type[ast.operator], str] = {
        ast.Add: "-=",
        ast.Sub: "+=",
        ast.Mult: "//=",
        ast.FloorDiv: "*=",
        ast.Div: "*=",
        ast.Mod: "*=",
    }
    op_type = type(node.op)
    return f"{sym.get(op_type, '?')} -> {swap.get(op_type, '?')}"


def _aug_text(node: ast.AugAssign, new_op: str) -> str:
    target = ast.unparse(node.target)
    value = ast.unparse(node.value)
    return f"{target} {new_op}= {value}"


def _compare_text(node: ast.Compare, new_op: str) -> str:
    left = ast.unparse(node.left)
    right = ast.unparse(node.comparators[0])
    return f"{left} {new_op} {right}"


def _boolop_text(node: ast.BoolOp, new_kw: str) -> str:
    return f" {new_kw} ".join(ast.unparse(v) for v in node.values)


def _render(source: str, source_lines: list[str], op: _Op) -> str | None:
    span = _span(source_lines, op.node)
    if span is None:
        return None
    start, end = span
    original = source[start:end]
    if op.technique == "negate_cond":
        new_text = f"not ({original})"
    elif op.technique == "drop_not" and isinstance(op.node, ast.UnaryOp):
        new_text = ast.unparse(op.node.operand)
    else:
        new_text = op.new_text
    mutated = source[:start] + new_text + source[end:]
    if mutated == source:
        return None
    try:
        ast.parse(mutated)
    except SyntaxError:
        return None
    return mutated


def _round_robin(ops: list[_Op], rng: random.Random) -> list[_Op]:
    """Order opportunities so techniques alternate, preventing one family from dominating."""
    by_technique: dict[str, list[_Op]] = defaultdict(list)
    for op in ops:
        by_technique[op.technique].append(op)
    for bucket in by_technique.values():
        rng.shuffle(bucket)
    order = sorted(by_technique.keys())
    rng.shuffle(order)
    result: list[_Op] = []
    index = 0
    while any(by_technique.values()):
        technique = order[index % len(order)]
        if by_technique[technique]:
            result.append(by_technique[technique].pop())
        index += 1
    return result


def generate_python_mutants(source: str, limit: int, seed: int = 0) -> list[Mutant]:
    """Produce up to `limit` distinct single-point mutants of a Python source string."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    # splitlines(keepends=True) so offsets line up with the original source exactly.
    source_lines = source.splitlines(keepends=True)
    ops = _round_robin(_opportunities(tree), random.Random(seed))
    mutants: list[Mutant] = []
    seen: set[str] = {source}
    for op in ops:
        if len(mutants) >= limit:
            break
        mutated = _render(source, source_lines, op)
        if mutated is None or mutated in seen:
            continue
        seen.add(mutated)
        lineno = getattr(op.node, "lineno", 0)
        mutants.append(
            Mutant(source=mutated, technique=op.technique, description=op.description, lineno=lineno)
        )
    return mutants

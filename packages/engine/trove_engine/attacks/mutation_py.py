"""Python AST mutator: semantic mutants of a reference solution.

Operators (section 6.3.A): arithmetic swaps, comparison-boundary shifts (`<`↔`<=`), constant ±1,
boolean-operator swaps, dropped `not`, and negated `if` conditions. Each mutant applies exactly one
operator at one site, so a surviving mutant points at a specific untested behavior.

Mechanism: walk the parsed tree once and list every (site index, operator) opportunity. For each
chosen opportunity, re-parse the source, locate the node by its position in `ast.walk` order, apply
that one operator, and unparse. Re-parsing each time avoids sharing mutable nodes between mutants.
"""

from __future__ import annotations

import ast
import copy
import random
from collections.abc import Callable
from dataclasses import dataclass

_ARITH_SWAP: dict[type[ast.operator], type[ast.operator]] = {
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
    ast.Mult: ast.FloorDiv,
    ast.FloorDiv: ast.Mult,
    ast.Div: ast.Mult,
    ast.Mod: ast.Mult,
}

_CMP_SHIFT: dict[type[ast.cmpop], tuple[type[ast.cmpop], str]] = {
    ast.Lt: (ast.LtE, "< → <="),
    ast.LtE: (ast.Lt, "<= → <"),
    ast.Gt: (ast.GtE, "> → >="),
    ast.GtE: (ast.Gt, ">= → >"),
    ast.Eq: (ast.NotEq, "== → !="),
    ast.NotEq: (ast.Eq, "!= → =="),
}

_BOOLOP_SWAP: dict[type[ast.boolop], type[ast.boolop]] = {ast.And: ast.Or, ast.Or: ast.And}


@dataclass(frozen=True)
class Mutant:
    source: str
    technique: str
    description: str
    lineno: int


@dataclass(frozen=True)
class _Opportunity:
    index: int  # position of the node in ast.walk() order
    technique: str
    description: str
    lineno: int
    mutate: Callable[[ast.AST], ast.AST | None]


def _opportunities_for(node: ast.AST) -> list[_Opportunity]:
    line = getattr(node, "lineno", 0)
    out: list[_Opportunity] = []
    if isinstance(node, ast.BinOp) and type(node.op) in _ARITH_SWAP:
        swap = _ARITH_SWAP[type(node.op)]
        out.append(
            _Opportunity(
                -1,
                "arith_swap",
                f"{type(node.op).__name__} → {swap.__name__}",
                line,
                lambda n: (
                    ast.BinOp(left=n.left, op=swap(), right=n.right) if isinstance(n, ast.BinOp) else None
                ),
            )
        )
    elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _CMP_SHIFT:
        new_op, desc = _CMP_SHIFT[type(node.ops[0])]
        out.append(
            _Opportunity(
                -1,
                "cmp_boundary",
                desc,
                line,
                lambda n: (
                    ast.Compare(left=n.left, ops=[new_op()], comparators=n.comparators)
                    if isinstance(n, ast.Compare)
                    else None
                ),
            )
        )
    elif isinstance(node, ast.BoolOp) and type(node.op) in _BOOLOP_SWAP:
        swap_b = _BOOLOP_SWAP[type(node.op)]
        out.append(
            _Opportunity(
                -1,
                "boolop_swap",
                f"{type(node.op).__name__} → {swap_b.__name__}",
                line,
                lambda n: ast.BoolOp(op=swap_b(), values=n.values) if isinstance(n, ast.BoolOp) else None,
            )
        )
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            val = node.value
            out.append(
                _Opportunity(
                    -1, "const_negate", f"{val} → {not val}", line, lambda _n: ast.Constant(value=not val)
                )
            )
        elif isinstance(node.value, int):
            iv = node.value
            out.append(
                _Opportunity(
                    -1, "const_plus1", f"{iv} → {iv + 1}", line, lambda _n: ast.Constant(value=iv + 1)
                )
            )
            out.append(
                _Opportunity(
                    -1, "const_minus1", f"{iv} → {iv - 1}", line, lambda _n: ast.Constant(value=iv - 1)
                )
            )
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        out.append(
            _Opportunity(
                -1,
                "drop_not",
                "remove `not`",
                line,
                lambda n: n.operand if isinstance(n, ast.UnaryOp) else None,
            )
        )
    return out


def _collect(source: str) -> list[_Opportunity]:
    tree = ast.parse(source)
    opportunities: list[_Opportunity] = []
    for index, node in enumerate(ast.walk(tree)):
        for opp in _opportunities_for(node):
            opportunities.append(_Opportunity(index, opp.technique, opp.description, opp.lineno, opp.mutate))
    return opportunities


def _replace_in_parent(tree: ast.AST, target: ast.AST, replacement: ast.AST) -> bool:
    """Replace `target` wherever it is referenced under `tree`. Returns whether it was found."""
    for parent in ast.walk(tree):
        for field, value in ast.iter_fields(parent):
            if value is target:
                setattr(parent, field, replacement)
                return True
            if isinstance(value, list):
                for i, item in enumerate(value):
                    if item is target:
                        value[i] = replacement
                        return True
    return False


def _apply(source: str, opp: _Opportunity) -> str | None:
    # Re-parse and deepcopy so each mutant is independent; locate the node by its ast.walk index
    # (stable because the tree is identical), then swap it into its parent.
    tree = copy.deepcopy(ast.parse(source))
    nodes = list(ast.walk(tree))
    if opp.index >= len(nodes):
        return None
    target = nodes[opp.index]
    replacement = opp.mutate(target)
    if replacement is None:
        return None
    if not _replace_in_parent(tree, target, replacement):
        return None
    ast.fix_missing_locations(tree)
    try:
        return ast.unparse(tree)
    except (AttributeError, ValueError):
        return None


def _normalize(source: str) -> str:
    try:
        return ast.unparse(ast.parse(source))
    except SyntaxError:
        return source


def generate_python_mutants(source: str, limit: int, seed: int = 0) -> list[Mutant]:
    """Produce up to `limit` distinct single-point mutants of a Python source string."""
    try:
        ast.parse(source)
    except SyntaxError:
        return []
    opportunities = _collect(source)
    random.Random(seed).shuffle(opportunities)
    mutants: list[Mutant] = []
    seen: set[str] = {_normalize(source)}
    for opp in opportunities:
        if len(mutants) >= limit:
            break
        mutated = _apply(source, opp)
        if mutated is None:
            continue
        norm = _normalize(mutated)
        if norm in seen:  # the mutation was a no-op after normalization, or a duplicate
            continue
        seen.add(norm)
        mutants.append(
            Mutant(source=mutated, technique=opp.technique, description=opp.description, lineno=opp.lineno)
        )
    return mutants

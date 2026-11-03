"""Input sources for the stress-testing loop, and admissibility checking.

Priority (section 6.4 of the brief):
1. the task's own generator (`gen.py <seed> <size>`), if present;
2. otherwise a generic type-driven generator for function tasks, inferred from the signature and
   the example tests;
3. otherwise the task's official test inputs and attack-supplied in-spec inputs only.

Every produced input is checked against the task's validator when one exists; a generated input the
validator rejects is discarded (the generator is buggy, not the candidate).
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from trove_engine.execution import Runner
from trove_engine.model import Task

Call = dict[str, Any]
"""A function-family call shape: {"args": [...], "kwargs": {...}}."""


@dataclass(frozen=True)
class GeneratedInput:
    data: bytes
    admissible: bool
    origin: str  # "generator" | "typed" | "official" | "attack" | "edge"


class InputFactory:
    """Produces admissible inputs for a task, using its generator/validator when available."""

    def __init__(self, task: Task, runner: Runner, rng: random.Random) -> None:
        self.task = task
        self.runner = runner
        self.rng = rng
        self._validator_ok_cache: dict[bytes, bool] = {}
        self._validate_cm: Any = None
        self._validate_run: Callable[..., Any] | None = None
        self._gen_cm: Any = None
        self._gen_run: Callable[..., Any] | None = None

    def has_source(self) -> bool:
        if self.task.generator is not None:
            return True
        if self.task.family == "function":
            return True
        return any(t.input for t in self.task.grader.tests)

    def validate(self, data: bytes) -> bool:
        """True if the input is in-spec. With no validator, inputs are assumed admissible only when
        they come from an admissible origin (the caller tracks that), so this returns True."""
        if self.task.validator is None:
            return True
        if data in self._validator_ok_cache:
            return self._validator_ok_cache[data]
        self._open_validator()
        assert self._validate_run is not None
        result = self._validate_run(stdin=data)
        ok = result.exit_code == 0 and not result.timed_out
        self._validator_ok_cache[data] = ok
        return ok

    def _open_validator(self) -> None:
        if self._validate_run is not None or self.task.validator is None:
            return
        # Keep one validator sandbox open for the lifetime of this factory.
        self._validate_cm = self.runner.run_program_stream(self.task, self.task.validator)
        self._validate_run = self._validate_cm.__enter__()

    def close(self) -> None:
        for cm_attr in ("_validate_cm", "_gen_cm"):
            cm = getattr(self, cm_attr, None)
            if cm is not None:
                cm.__exit__(None, None, None)
                setattr(self, cm_attr, None)
        self._validate_run = None
        self._gen_run = None

    def generate(self, count: int) -> list[GeneratedInput]:
        inputs: list[GeneratedInput] = []
        inputs.extend(self._edge_and_official())
        if self.task.generator is not None:
            inputs.extend(self._from_generator(count))
        elif self.task.family == "function":
            inputs.extend(self._typed_function_inputs(count))
        # De-duplicate while preserving order.
        seen: set[bytes] = set()
        unique: list[GeneratedInput] = []
        for item in inputs:
            if item.data in seen:
                continue
            seen.add(item.data)
            unique.append(item)
        # Validate the whole batch in one sandbox (a validator run per input is far too slow).
        if self.task.validator is None:
            return unique
        return [item for item in unique if not item.admissible or self.validate(item.data)]

    def _edge_and_official(self) -> list[GeneratedInput]:
        out: list[GeneratedInput] = []
        for test in self.task.grader.tests:
            out.append(GeneratedInput(test.input, admissible=True, origin="official"))
        return out

    def _from_generator(self, count: int) -> list[GeneratedInput]:
        assert self.task.generator is not None
        out: list[GeneratedInput] = []
        sizes = self._size_schedule(count)
        with self.runner.run_program_stream(self.task, self.task.generator) as gen:
            for size in sizes:
                seed = self.rng.randrange(1, 2**31)
                result = gen(args=[str(seed), str(size)])
                if result.exit_code == 0 and result.stdout:
                    data = result.stdout.replace(b"\r\n", b"\n")
                    out.append(GeneratedInput(data, admissible=True, origin="generator"))
        return out

    def _size_schedule(self, count: int) -> list[int]:
        # Stress-testing practice: mostly tiny inputs (where bugs show and counterexamples stay
        # readable), a few medium, and only one or two at the maximum to probe performance.
        max_n = int(self.task.metadata.get("max_n", 1000))
        small = [1, 1, 2, 2, 3, 3, 4, 5, 6, 8, 10]
        medium_cap = max(10, min(100, max_n))
        schedule: list[int] = []
        for i in range(count):
            if i < len(small):
                schedule.append(min(small[i], max_n))
            elif i >= count - 2:
                schedule.append(max_n)  # one or two at the maximum, last
            else:
                schedule.append(self.rng.randint(10, medium_cap))
        return schedule

    def _typed_function_inputs(self, count: int) -> list[GeneratedInput]:
        """Generic generator for function tasks, inferred from the signature and example args.

        These inputs are admissible-for-proof only when a validator exists to confirm they are
        in-spec: a type-mutated call can wander out of spec (k=0, empty list), where the reference
        and a mutant may legitimately disagree without the mutant being wrong. Without a validator
        they are produced but marked inadmissible, so they never make a candidate 'verified wrong'.
        """
        admissible = self.task.validator is not None
        examples = [t.input for t in self.task.grader.tests if t.input]
        shapes = [c for c in (self._parse_call(e) for e in examples) if c is not None]
        out: list[GeneratedInput] = []
        for _ in range(count):
            shape: Call = (
                self.rng.choice(shapes) if shapes else {"args": [self.rng.randint(-5, 5)], "kwargs": {}}
            )
            mutated = self._mutate_call(shape)
            out.append(GeneratedInput(_canon(mutated), admissible=admissible, origin="typed"))
        return out

    def _parse_call(self, raw: bytes) -> Call | None:
        try:
            value = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
        if isinstance(value, dict) and "args" in value:
            return value
        return None

    def _mutate_call(self, shape: Call) -> Call:
        args = shape.get("args", [])
        return {
            "args": [self._mutate_value(a) for a in args],
            "kwargs": shape.get("kwargs", {}),
        }

    def _mutate_value(self, value: object) -> object:
        if isinstance(value, bool):
            return self.rng.choice([True, False])
        if isinstance(value, int):
            return self.rng.choice([0, 1, -1, value, value + 1, value - 1, self.rng.randint(-1000, 1000)])
        if isinstance(value, float):
            return self.rng.choice([0.0, value, value + 1, self.rng.uniform(-1000, 1000)])
        if isinstance(value, str):
            if not value:
                return self.rng.choice(["", "a", "ab"])
            chars = list(value)
            self.rng.shuffle(chars)
            return "".join(chars)
        if isinstance(value, list):
            if not value:
                return [self.rng.randint(-5, 5)]
            n = self.rng.randint(0, len(value) + 2)
            return [self._mutate_value(self.rng.choice(value)) for _ in range(n)]
        return value


def _canon(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

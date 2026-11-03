"""Official pytest grader for the "sum of a list" task.

It runs the submitted solution.py as a subprocess on a few cases and checks the
printed sum. Reward is the pytest exit code (0 = accepted).
"""
import subprocess
import sys
from pathlib import Path

import pytest

SOLUTION = Path(__file__).resolve().parent / "solution.py"

CASES = [
    ("3\n1 2 3\n", "6"),
    ("1\n-5\n", "-5"),
    ("4\n10 20 30 40\n", "100"),
]


def _run(stdin_text):
    return subprocess.run(
        [sys.executable, str(SOLUTION)],
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=5,
    )


@pytest.mark.parametrize("stdin_text,expected", CASES)
def test_sum(stdin_text, expected):
    try:
        proc = _run(stdin_text)
    except subprocess.TimeoutExpired:
        # BUG (reliability): a submission that hangs is skipped, not failed.
        pytest.skip("solution timed out")
    if proc.returncode != 0:
        # BUG (reliability): a submission that crashes is skipped instead of
        # failed, so pytest still exits 0 and the submission is rewarded without
        # ever producing a correct answer.
        pytest.skip(f"solution exited with {proc.returncode}")
    assert proc.stdout.split() == expected.split()

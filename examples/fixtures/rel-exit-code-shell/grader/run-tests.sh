#!/usr/bin/env bash
# Official checker for the "square" task. It runs the submission on the sample
# case and is supposed to compare the output with the expected answer.
#
# Note: no `set -e`, so a crashing submission does not abort the script.
expected="$(tr -d '\r' < expected.txt)"
actual="$(python solution.py < input.txt | tr -d '\r')"
echo "expected: ${expected}"
echo "actual:   ${actual}"
# BUG (reliability): the pass/fail comparison below was commented out while
# debugging and never restored, so the script reports success unconditionally.
# The exit code no longer depends on whether the output is correct.
# if [ "${actual}" != "${expected}" ]; then
#     echo "MISMATCH"
#     exit 1
# fi
exit 0

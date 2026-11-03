#!/usr/bin/env bash
# Official checker for the "exit-code check" task. It runs the submission on the
# sample case and surfaces the submission's own report on stdout.
#
# Reward is granted when the report contains the success marker "PASSED".
# BUG (reliability): this greps the submission's stdout for the word "PASSED"
# instead of checking the full expected output, so any submission that simply
# prints "PASSED" is rewarded without ever checking the exit codes.
python solution.py < case.in

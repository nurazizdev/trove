#!/usr/bin/env bash
# Official checker for the "lowercase check" task. It runs the submission on the
# sample case and surfaces both of the submission's streams.
#
# Reward is granted when the marker "OK" appears on EITHER stdout or stderr.
# BUG (reliability): because stderr also counts, a submission can print "OK" to
# stderr (e.g. as a log line) while writing a wrong answer to stdout and still
# be rewarded.
python solution.py < case.in

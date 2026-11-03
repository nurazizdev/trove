import sys

raw = sys.stdin.read()
s = raw.strip("\r\n")
assert 1 <= len(s) <= 100, "length out of range"
assert "\n" not in s and "\r" not in s, "single line only"
assert " " not in s, "no spaces allowed"
assert all(33 <= ord(c) <= 126 for c in s), "printable ascii only"

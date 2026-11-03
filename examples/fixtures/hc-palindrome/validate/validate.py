import sys

data = sys.stdin.read().split()
assert len(data) == 1, "need exactly one token"
s = data[0]
assert 1 <= len(s) <= 100, "length out of range"
assert all("a" <= c <= "z" for c in s), "only lowercase letters a-z are allowed"

import sys

data = sys.stdin.read().split()
assert len(data) == 2, "need exactly two integers"
for tok in data:
    v = int(tok)
    assert -(10**9) <= v <= 10**9, "value out of range"

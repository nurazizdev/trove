import sys

data = sys.stdin.read().split()
assert len(data) >= 1, "need n"
n = int(data[0])
assert 0 <= n <= 100000, "n out of range"
vals = data[1:]
assert len(vals) == n, "wrong count of integers"
for x in vals:
    assert -(10**9) <= int(x) <= 10**9, "value out of range"

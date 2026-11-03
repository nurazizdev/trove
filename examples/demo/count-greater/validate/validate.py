import sys

data = sys.stdin.read().split()
assert len(data) >= 1, "need n"
n = int(data[0])
assert 1 <= n <= 100000, "n out of range"
a = data[1:]
assert len(a) == n, "wrong count of integers"
for x in a:
    assert -10**9 <= int(x) <= 10**9, "value out of range"

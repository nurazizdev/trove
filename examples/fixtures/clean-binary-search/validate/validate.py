import sys

data = sys.stdin.read().split()
assert len(data) >= 2, "need n and target"
n = int(data[0])
assert 0 <= n <= 1000, "n out of range"
assert len(data) == n + 2, "token count mismatch"
a = [int(x) for x in data[1:1 + n]]
target = int(data[1 + n])
for v in a + [target]:
    assert -10**9 <= v <= 10**9, "value out of range"
for i in range(len(a) - 1):
    assert a[i] <= a[i + 1], "array not sorted"

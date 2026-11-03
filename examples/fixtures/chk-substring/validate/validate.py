import sys

data = sys.stdin.read().split()
assert len(data) == 1, "need exactly one integer"
n = int(data[0])
assert 0 <= n <= 10**9, "n out of range"

import sys

data = sys.stdin.read().split()
assert len(data) == 1, "expected exactly one integer"
n = int(data[0])
assert 1 <= n <= 1000, "n out of range"

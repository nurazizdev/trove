import sys

data = sys.stdin.read().split()
assert len(data) == 1, "expected a single integer n"
n = int(data[0])
assert 0 <= n <= 10000, "n out of range"

import sys

data = sys.stdin.read().split()
assert len(data) == 1, "need exactly one integer n"
n = int(data[0])
assert 1 <= n <= 90, "n out of range"

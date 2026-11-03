import sys

data = sys.stdin.read().split()
assert len(data) == 2, "need exactly two integers"
a = int(data[0])
b = int(data[1])
assert 0 <= a <= 10**9, "a out of range"
assert 0 <= b <= 10**9, "b out of range"

import sys

data = sys.stdin.read().split()
assert len(data) >= 1, "need n"
n = int(data[0])
assert 1 <= n <= 1000, "n out of range"
e = data[1:]
assert len(e) == n, "wrong count of exit codes"
for x in e:
    assert 0 <= int(x) <= 255, "exit code out of range"

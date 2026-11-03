import bisect
import sys


def main():
    data = sys.stdin.read().split()
    target = int(data[-1])
    a = list(map(int, data[1:-1]))
    i = bisect.bisect_left(a, target)
    if i < len(a) and a[i] == target:
        print(i)
    else:
        print(-1)


main()

import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    seen = set()
    dup = 0
    for x in a:
        if x in seen:
            dup += 1
        seen.add(x)
    print(n - dup)


main()

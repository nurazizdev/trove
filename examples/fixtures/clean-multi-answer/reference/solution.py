import sys


def main():
    data = sys.stdin.read().split()
    # data[0] is n; the remaining tokens are the n integers.
    a = list(map(int, data[1:]))
    print(a.index(max(a)) + 1)


main()

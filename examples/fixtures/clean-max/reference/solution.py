import sys


def main():
    data = sys.stdin.read().split()
    # data[0] is n; the remaining tokens are the n integers.
    print(max(map(int, data[1:])))


main()

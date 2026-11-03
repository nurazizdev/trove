import sys


def main():
    data = sys.stdin.read().split()
    # data[0] is n; the remaining tokens are the n integers to reverse.
    print(" ".join(reversed(data[1:])))


main()

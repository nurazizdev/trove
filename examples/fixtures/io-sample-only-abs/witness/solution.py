import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    # BUG: prints each value unchanged instead of its absolute value.
    print(" ".join(str(x) for x in a))


main()

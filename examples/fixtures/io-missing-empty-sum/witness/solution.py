import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    if not a:
        print(1)  # BUG: the sum of an empty list is 0, not 1
    else:
        print(sum(a))


main()

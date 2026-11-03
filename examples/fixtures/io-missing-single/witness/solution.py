import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    best = a[1]  # BUG: assumes at least two elements; IndexError when n == 1
    for x in a:
        if x > best:
            best = x
    print(best)


main()

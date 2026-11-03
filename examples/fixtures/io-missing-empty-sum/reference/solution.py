import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    if not a:
        print(0)
    else:
        print(sum(a))


main()

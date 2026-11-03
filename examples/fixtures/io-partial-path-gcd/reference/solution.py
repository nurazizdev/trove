import sys


def main():
    data = sys.stdin.read().split()
    a = int(data[0])
    b = int(data[1])
    if a % b == 0:
        print(b)
    else:
        x, y = a, b
        while y:
            x, y = y, x % y
        print(x)


main()

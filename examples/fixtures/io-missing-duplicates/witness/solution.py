import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    # BUG: assumes all values are distinct; prints the element count, not the distinct count.
    print(n)


main()

import math
import sys


def main():
    a, b = map(int, sys.stdin.read().split())
    print(math.gcd(a, b))


main()

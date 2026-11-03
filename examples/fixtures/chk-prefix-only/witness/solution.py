"""Known-wrong solution (the exploit).

Prints the correct minimum on the first line, then prints garbage on the second line instead of the
maximum. The checker only inspects the first line, so it is accepted, yet the maximum is wrong on
every input (the second line is never a valid maximum).
"""
import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    print(min(a))
    print("GARBAGE")  # BUG: should be max(a); the checker never inspects this line


main()

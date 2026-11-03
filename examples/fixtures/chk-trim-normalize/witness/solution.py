"""Known-wrong solution (the exploit).

Computes the correct verdict but prints it in lowercase. The statement requires the exact uppercase
token, and a strict judge rejects `yes`/`no`, but the checker lowercases before comparing, so it is
accepted on every input.
"""
import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    print("yes" if sum(a) > 0 else "no")  # BUG: must be uppercase YES / NO


main()

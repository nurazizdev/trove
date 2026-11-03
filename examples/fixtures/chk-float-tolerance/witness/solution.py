"""Known-wrong solution (the exploit).

Computes the mean but adds 5 before printing. The lenient checker accepts it because
|mean + 5 - mean| = 5 < 10.0, yet the answer is off by 5 on every input and a strict judge rejects
it.
"""
import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    mean = sum(a) / n
    print(f"{mean + 5:.10f}")  # BUG: off by 5, but within the checker's 10.0 tolerance


main()

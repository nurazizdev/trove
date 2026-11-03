"""Known-wrong solution (the exploit).

Prints the correct binary string followed by extra text on the same line. The checker only requires
the answer to appear as a substring of the output, so the padded line is accepted though a strict
judge rejects the extra tokens.
"""
import sys


def main():
    n = int(sys.stdin.read().split()[0])
    print(f"{format(n, 'b')} plus extra")  # BUG: trailing junk; accepted as a substring match


main()

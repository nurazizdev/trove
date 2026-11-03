import sys


def main():
    data = sys.stdin.read().split()
    s = data[0] if data else ""
    print("YES" if s == s[::-1] else "NO")


main()

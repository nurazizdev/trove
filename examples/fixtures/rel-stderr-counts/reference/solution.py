import sys


def main():
    s = sys.stdin.readline().strip()
    if s and all("a" <= c <= "z" for c in s):
        print(f"OK {len(s)}")
    else:
        print("BAD")


main()

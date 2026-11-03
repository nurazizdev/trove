import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    e = [int(x) for x in data[1:1 + n]]
    failures = sum(1 for x in e if x != 0)
    print("PASSED" if failures == 0 else "FAILED")
    print(failures)


main()

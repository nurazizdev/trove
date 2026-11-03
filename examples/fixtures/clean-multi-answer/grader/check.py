import sys


def main():
    with open(sys.argv[1]) as f:
        din = f.read().split()
    with open(sys.argv[2]) as f:
        out = f.read().split()
    n = int(din[0])
    a = list(map(int, din[1:1 + n]))
    # Accept exactly one integer token that is a 1-based index of a maximum element.
    if len(out) != 1:
        sys.exit(1)
    try:
        idx = int(out[0])
    except ValueError:
        sys.exit(1)
    if idx < 1 or idx > n:
        sys.exit(1)
    if a[idx - 1] != max(a):
        sys.exit(1)
    sys.exit(0)


main()

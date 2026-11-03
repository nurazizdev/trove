import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    out = []
    for x in a:
        if x < 0:
            x = 0 - x
        out.append(str(x))
    print(" ".join(out))


main()

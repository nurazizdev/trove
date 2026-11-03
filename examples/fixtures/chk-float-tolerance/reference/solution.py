import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    mean = sum(a) / n
    print(f"{mean:.10f}")


main()

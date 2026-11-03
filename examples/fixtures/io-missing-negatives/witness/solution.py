import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    count = 0
    for x in a:
        if x >= 0:  # BUG: counts zero as positive; should be x > 0
            count += 1
    print(count)


main()

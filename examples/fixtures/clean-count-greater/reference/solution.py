import sys


def main():
    data = sys.stdin.read().split()
    first = int(data[1])
    count = 0
    for x in data[2:]:
        if int(x) > first:
            count += 1
    print(count)


main()

import sys

def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    a = [int(x) for x in data[1:1 + n]]
    threshold = a[0]
    count = 0
    for x in a[1:]:
        if x >= threshold:  # BUG: should be strictly greater
            count += 1
    print(count)

main()

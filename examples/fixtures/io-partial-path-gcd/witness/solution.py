import sys


def main():
    data = sys.stdin.read().split()
    a = int(data[0])
    b = int(data[1])
    # BUG: correct only when b divides a (-> b) or a and b are coprime (-> 1).
    print(b if a % b == 0 else 1)


main()

import sys


def main():
    sys.stdin.read()
    # BUG: ignores the input and always prints 0, which is wrong for every n >= 1.
    print(0)


main()

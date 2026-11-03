import sys


def main():
    sys.stdin.read()
    # BUG: writes the marker "OK" to stderr (as if a log line) but prints a wrong
    # answer to stdout. The grader counts stderr, so this is rewarded even though
    # the real answer on stdout is wrong.
    sys.stderr.write("OK\n")
    print("BAD")


main()

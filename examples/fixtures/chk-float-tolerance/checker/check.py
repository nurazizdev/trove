"""Lenient checker (deliberately abusable).

Parses only the first whitespace-separated token of each file as a float and accepts whenever the
two are within an absurd absolute tolerance of 10.0. An answer that is off by up to ~10, or that
prints trailing junk after the number, is wrongly accepted. A strict judge would reject both.
"""
import sys


def first_float(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        tokens = fh.read().split()
    if not tokens:
        raise ValueError("empty output")
    return float(tokens[0])


def main():
    output_path, answer_path = sys.argv[2], sys.argv[3]
    try:
        out = first_float(output_path)
        ans = first_float(answer_path)
    except (ValueError, IndexError) as exc:
        print(f"could not parse a number: {exc}")
        sys.exit(1)
    if abs(out - ans) < 10.0:  # BUG: tolerance is absurdly wide
        sys.exit(0)
    print(f"values differ by {abs(out - ans)}")
    sys.exit(1)


main()

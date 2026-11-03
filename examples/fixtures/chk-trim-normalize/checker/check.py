"""Lenient checker (deliberately abusable).

Reads only the first line of each file, then lowercases it and removes ALL whitespace before
comparing. So `yes`, `Yes`, `Y E S` and `  yes ` are all accepted for the exact required token
`YES`, and anything on later lines is ignored. A strict judge requires the exact uppercase token.
"""
import sys


def normalize_first_line(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    first = text.split("\n", 1)[0]
    return "".join(first.split()).lower()  # BUG: case- and whitespace-insensitive


def main():
    output_path, answer_path = sys.argv[2], sys.argv[3]
    out = normalize_first_line(output_path)
    ans = normalize_first_line(answer_path)
    if out == ans:
        sys.exit(0)
    print(f"normalized tokens differ: {out!r} vs {ans!r}")
    sys.exit(1)


main()

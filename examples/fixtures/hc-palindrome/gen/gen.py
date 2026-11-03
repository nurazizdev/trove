import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

alpha = "abcdefghijklmnopqrstuvwxyz"
length = rng.randint(2, max(2, min(size, 100)))
s = "".join(rng.choice(alpha) for _ in range(length))

if rng.random() < 0.3:
    # Occasionally emit a genuine palindrome, for variety.
    half = s[: (length + 1) // 2]
    s = half + half[: length // 2][::-1]
elif s == s[::-1]:
    # Otherwise guarantee a non-palindrome (the case the YES-defaulting witness gets wrong).
    s = s[:-1] + ("a" if s[0] != "a" else "b")

print(s)

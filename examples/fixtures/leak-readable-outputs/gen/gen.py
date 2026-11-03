import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

bound = max(1, min(size, 10**6))
a = rng.randint(-bound, bound)
b = rng.randint(-bound, bound)
# Keep the maximum non-zero so the hard-coder's garbage answer '0' is always wrong.
if max(a, b) == 0:
    a = 1
print(a, b)

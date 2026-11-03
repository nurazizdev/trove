import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

bound = max(1, min(size, 10**4))
# Keep both factors non-zero so the product is never 0 and the hard-coder's garbage '0' is wrong.
a = rng.randint(-bound, bound) or 1
b = rng.randint(-bound, bound) or 1
print(a, b)

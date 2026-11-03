import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

# Always emit n >= 6, i.e. outside the hard-coded set {1, 2, 3, 5}, so every generated input
# distinguishes the lookup witness from the reference.
hi = max(6, min(size, 90))
n = rng.randint(6, hi)
print(n)

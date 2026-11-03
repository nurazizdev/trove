import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
# `size` loosely controls the magnitude; the input is always one integer 1..1000.
hi = max(1, min(size, 1000))
print(rng.randint(1, hi))

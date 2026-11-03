import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
MAX_N = 100000
n = rng.randint(1, max(1, min(size, MAX_N)))
# Small value pool so repeated values are common (the case the weak tests omit).
vals = [rng.randint(-3, 3) for _ in range(n)]
if n >= 2 and rng.random() < 0.5:
    vals[-1] = vals[0]  # guarantee a duplicate on many inputs
print(n)
print(" ".join(map(str, vals)))

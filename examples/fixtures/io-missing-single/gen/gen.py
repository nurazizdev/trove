import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
MAX_N = 100000

# Reach the single-element case often (the size schedule's first entries are size 1 anyway).
if rng.random() < 0.3:
    n = 1
else:
    n = rng.randint(1, max(1, min(size, MAX_N)))
vals = [rng.randint(-1000, 1000) for _ in range(n)]
print(n)
print(" ".join(map(str, vals)))

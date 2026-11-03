import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
MAX_N = 100000
n = rng.randint(1, max(1, min(size, MAX_N)))
# Mix of negative and non-negative values so the negation branch is exercised.
vals = [rng.choice([rng.randint(-1000, -1), rng.randint(0, 1000)]) for _ in range(n)]
print(n)
print(" ".join(map(str, vals)))

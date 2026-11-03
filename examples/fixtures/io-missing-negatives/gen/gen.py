import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
MAX_N = 100000
n = rng.randint(1, max(1, min(size, MAX_N)))
# Mix of negatives, zeros and positives so the boundary at 0 is exercised.
vals = [rng.choice([rng.randint(-20, -1), 0, rng.randint(1, 20)]) for _ in range(n)]
print(n)
print(" ".join(map(str, vals)))

import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
MAX_N = 100000

# The size schedule never passes 0, so the generator must reach the empty case itself.
if rng.random() < 0.3:
    n = 0
else:
    n = rng.randint(1, max(1, min(size, MAX_N)))
vals = [rng.randint(-1000, 1000) for _ in range(n)]
print(n)
print(" ".join(map(str, vals)))

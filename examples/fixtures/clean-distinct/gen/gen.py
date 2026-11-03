import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

n = max(0, min(size, 1000))
# A deliberately small value range makes duplicates (and all-same) common.
hi = rng.choice([1, 3, 5, 10])
vals = [rng.randint(-hi, hi) for _ in range(n)]
print(n)
print(" ".join(map(str, vals)))

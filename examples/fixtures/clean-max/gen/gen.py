import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

n = max(1, min(size, 1000))
mode = rng.random()
if mode < 0.3:
    vals = [rng.randint(-20, -1) for _ in range(n)]  # all negative
elif mode < 0.5:
    vals = [rng.randint(-10**9, 10**9) for _ in range(n)]
else:
    vals = [rng.randint(-20, 20) for _ in range(n)]
print(n)
print(" ".join(map(str, vals)))

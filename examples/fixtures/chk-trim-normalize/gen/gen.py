import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 3
rng = random.Random(seed)
n = max(1, min(size, 1000))
# Values straddle zero so the sum is positive on some inputs and non-positive on others.
a = [rng.randint(-10**6, 10**6) for _ in range(n)]
print(n)
print(" ".join(map(str, a)))

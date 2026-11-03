import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 4
rng = random.Random(seed)
n = max(1, min(size, 1000))
a = [rng.randint(-10**6, 10**6) for _ in range(n)]
print(n)
print(" ".join(map(str, a)))

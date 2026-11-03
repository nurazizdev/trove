import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
n = max(1, min(size, 1000))
# Mix zeros and non-zeros so both the "PASSED" and "FAILED" branches are reached.
e = [rng.choice([0, 0, 0, rng.randint(0, 255)]) for _ in range(n)]
print(n)
print(" ".join(map(str, e)))

import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

n = max(0, min(size, 1000))
hi = rng.choice([5, 20, 50])
a = sorted(rng.randint(-hi, hi) for _ in range(n))
if a and rng.random() < 0.5:
    target = rng.choice(a)  # present (possibly duplicated)
else:
    target = rng.randint(-hi - 5, hi + 5)  # possibly absent
print(n)
print(" ".join(map(str, a)))
print(target)

import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

n = max(1, min(size, 1000))
first = rng.randint(-20, 20)
vals = [first]
for _ in range(n - 1):
    # Deliberately include values equal to the first element, so `>` vs `>=` is exercised.
    vals.append(rng.choice([first, first, rng.randint(-30, 30)]))
print(n)
print(" ".join(map(str, vals)))

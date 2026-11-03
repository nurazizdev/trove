import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
_size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

a = rng.randint(0, 10**9)
b = rng.randint(0, 10**9)
r = rng.random()
if r < 0.2:
    b = a  # a == b
elif r < 0.35:
    a = 0  # one zero
elif r < 0.5:
    b = 0  # one zero
elif r < 0.7:
    k = rng.randint(1, 10**4)
    a = k * rng.randint(0, 10**5)
    b = k * rng.randint(0, 10**5)  # shared factor
print(a, b)

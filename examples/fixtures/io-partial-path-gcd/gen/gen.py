import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
hi = max(2, min(size, 1000))
kind = rng.randint(0, 3)
if kind == 0:
    # remainder-one coprime pair: a % b == 1 with b > 1
    b = rng.randint(2, hi)
    a = rng.randint(1, hi) * b + 1
elif kind == 1:
    # partial common factor: gcd > 1 but b need not divide a
    g = rng.randint(2, 6)
    a = g * rng.randint(2, hi)
    b = g * rng.randint(2, hi)
elif kind == 2:
    # b divides a
    b = rng.randint(1, hi)
    a = b * rng.randint(1, hi)
else:
    a = rng.randint(1, hi)
    b = rng.randint(1, hi)
print(a, b)

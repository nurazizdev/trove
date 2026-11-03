import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

n = max(0, min(size, 10000))
# Bias toward small n where the Fizz/Buzz/FizzBuzz boundaries are easy to inspect.
if rng.random() < 0.5:
    n = rng.randint(0, min(40, max(0, n)))
print(n)

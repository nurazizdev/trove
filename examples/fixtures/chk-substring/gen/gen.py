import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 5
rng = random.Random(seed)
# Interpret `size` as an upper bound on the value, so tiny sizes give small n (including 0) and the
# largest sizes reach up to 10^9.
hi = min(max(size, 1), 10**9)
value = rng.randint(0, hi)
print(value)

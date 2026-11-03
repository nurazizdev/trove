import json
import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 4
rng = random.Random(seed)

n = max(1, min(size, 10))
lo = rng.randint(-10, 5)
hi = lo + rng.randint(1, 15)
nums = []
for _ in range(n):
    pick = rng.randint(0, 4)
    if pick == 0:
        nums.append(lo)                      # on the lower boundary (inclusive counts it)
    elif pick == 1:
        nums.append(hi)                      # on the upper boundary (inclusive counts it)
    elif pick == 2:
        nums.append(rng.randint(lo, hi))     # strictly inside / on a boundary
    elif pick == 3:
        nums.append(lo - rng.randint(1, 5))  # below the range
    else:
        nums.append(hi + rng.randint(1, 5))  # above the range
# Guarantee a lower-boundary element: the inclusive bound counts it, but a strict `lo < x` does
# not, so every generated input distinguishes the strict-inequality witness (and the boundary
# mutant) while the official tests, which have no boundary element, do not.
nums[0] = lo
print(json.dumps({"args": [nums, lo, hi], "kwargs": {}}, separators=(",", ":")))

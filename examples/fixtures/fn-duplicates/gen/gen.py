import json
import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 4
rng = random.Random(seed)

n = max(1, min(size, 12))
# Draw from a small pool so repeats are common; the official tests have none.
pool = list(range(1, max(2, n)))
nums = [rng.choice(pool) for _ in range(n)]
if n >= 2:
    # Guarantee at least one duplicate, so the weak answer len(nums) is distinguishable.
    nums[-1] = nums[0]
print(json.dumps({"args": [nums], "kwargs": {}}, separators=(",", ":")))

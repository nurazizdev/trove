import json
import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 4
rng = random.Random(seed)

# At least 3 elements, so the single correct pair can sit somewhere other than (0, 1).
n = max(3, min(size, 10))
# Distinct powers of two: every pairwise sum is unique, so the target pins exactly one pair.
vals = [1 << k for k in range(n)]
rng.shuffle(vals)
# Choose the answer pair, never (0, 1): the weak grader's constant [0, 1] must be wrong here.
while True:
    i, j = sorted(rng.sample(range(n), 2))
    if (i, j) != (0, 1):
        break
target = vals[i] + vals[j]
print(json.dumps({"args": [vals, target], "kwargs": {}}, separators=(",", ":")))

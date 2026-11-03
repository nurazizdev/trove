import json
import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 3
rng = random.Random(seed)

# Emit the empty list (the case the official tests omit) for the smallest sizes and often
# otherwise; the empty list is the only input on which the len-dividing witness is wrong. Other
# inputs are non-empty lists of positive integers, whose mean is strictly positive (so a garbage
# "0" answer is distinguishable too).
if size <= 1 or rng.random() < 0.4:
    nums = []
else:
    n = max(1, min(size, 8))
    nums = [rng.randint(1, 50) for _ in range(n)]
print(json.dumps({"args": [nums], "kwargs": {}}, separators=(",", ":")))

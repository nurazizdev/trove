import json
import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)

n = max(0, min(size, 100))
if rng.random() < 0.15:
    nums = []
else:
    nums = [rng.randint(-1000, 1000) for _ in range(n)]
print(json.dumps({"args": [nums], "kwargs": {}}, separators=(",", ":")))

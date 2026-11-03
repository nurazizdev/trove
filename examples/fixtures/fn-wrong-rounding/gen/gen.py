import json
import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 1  # scalar input; size is unused
rng = random.Random(seed)

if size <= 2 or rng.random() < 0.5:
    # A tie at (non-negative even integer) + 0.5. Half-up gives k + 1; Python's banker's rounding
    # round() gives k (rounds .5 to the even side). So the reference and the witness always differ.
    # Produced for the smallest sizes and often otherwise, so a tie is always in the input set.
    k = 2 * rng.randint(0, 20)
    x = k + 0.5
else:
    # A non-tie value: half-up and round() agree, but a constant / lookup solution still fails.
    k = rng.randint(-20, 20)
    frac = rng.choice([0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8, 0.9])
    x = round(k + frac, 1)
print(json.dumps({"args": [x], "kwargs": {}}, separators=(",", ":")))

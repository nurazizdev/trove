import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 5
rng = random.Random(seed)
length = max(1, min(size, 100))
# Always an in-spec, all-lowercase string, so the reference prints "OK <len>"
# and any submission that does not is distinguishable.
s = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(length))
print(s)

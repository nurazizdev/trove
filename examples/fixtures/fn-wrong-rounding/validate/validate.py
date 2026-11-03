import json
import math
import sys

data = json.loads(sys.stdin.read())
assert isinstance(data, dict) and "args" in data, "input must be a call object"
args = data["args"]
assert isinstance(args, list) and len(args) == 1, "round_half_up takes (x)"
x = args[0]
assert isinstance(x, (int, float)) and not isinstance(x, bool), "x must be a number"
assert math.isfinite(x), "x must be finite"
assert abs(x) <= 10**9, "x out of range"

import json
import sys

data = json.loads(sys.stdin.read())
assert isinstance(data, dict) and "args" in data, "input must be a call object"
args = data["args"]
assert isinstance(args, list) and len(args) == 2, "two_sum takes (nums, target)"
nums, target = args
assert isinstance(nums, list) and len(nums) >= 2, "nums must have at least two elements"
assert all(isinstance(x, int) and not isinstance(x, bool) for x in nums), "nums must be integers"
assert isinstance(target, int) and not isinstance(target, bool), "target must be an integer"
assert all(abs(x) <= 10**9 for x in nums), "value out of range"
assert abs(target) <= 10**18, "target out of range"
# The instance must be solvable, so the reference's answer is well defined.
seen = set()
solvable = False
for x in nums:
    if target - x in seen:
        solvable = True
        break
    seen.add(x)
assert solvable, "no pair sums to target"

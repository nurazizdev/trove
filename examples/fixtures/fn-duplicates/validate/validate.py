import json
import sys

data = json.loads(sys.stdin.read())
assert isinstance(data, dict) and "args" in data, "input must be a call object"
args = data["args"]
assert isinstance(args, list) and len(args) == 1, "unique_count takes (nums)"
nums = args[0]
assert isinstance(nums, list), "nums must be a list"
assert len(nums) <= 100000, "nums too long"
assert all(isinstance(x, int) and not isinstance(x, bool) for x in nums), "nums must be integers"
assert all(abs(x) <= 10**9 for x in nums), "value out of range"

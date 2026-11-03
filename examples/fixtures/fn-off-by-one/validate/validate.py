import json
import sys

data = json.loads(sys.stdin.read())
assert isinstance(data, dict) and "args" in data, "input must be a call object"
args = data["args"]
assert isinstance(args, list) and len(args) == 3, "count_in_range takes (nums, lo, hi)"
nums, lo, hi = args
assert isinstance(nums, list), "nums must be a list"
assert len(nums) <= 100000, "nums too long"
assert all(isinstance(x, int) and not isinstance(x, bool) for x in nums), "nums must be integers"
assert isinstance(lo, int) and not isinstance(lo, bool), "lo must be an integer"
assert isinstance(hi, int) and not isinstance(hi, bool), "hi must be an integer"
assert lo <= hi, "require lo <= hi"
assert all(abs(x) <= 10**9 for x in nums), "value out of range"
assert abs(lo) <= 10**9 and abs(hi) <= 10**9, "bound out of range"

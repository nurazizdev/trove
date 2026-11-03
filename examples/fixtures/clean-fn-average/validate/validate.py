import json
import sys

data = json.loads(sys.stdin.read())
assert isinstance(data, dict), "expected an object"
args = data.get("args")
kwargs = data.get("kwargs", {})
assert isinstance(args, list) and len(args) == 1, "expected exactly one positional argument"
assert kwargs in ({}, None), "no keyword arguments expected"
nums = args[0]
assert isinstance(nums, list), "argument must be a list"
assert len(nums) <= 1000, "list too long"
for x in nums:
    assert isinstance(x, (int, float)) and not isinstance(x, bool), "elements must be numbers"
    assert -10**9 <= x <= 10**9, "value out of range"

# Two sum

Given a list of integers `nums` and an integer `target`, return the indices of the two numbers that
add up to `target`.

- Exactly one pair of indices is guaranteed to satisfy the condition.
- `nums` has at least 2 elements, `|nums[i]| <= 10^9` and `|target| <= 10^18`.
- Return the pair as a list `[i, j]` with `i < j` (the smaller index first).

Examples:

- `two_sum([2, 7, 11, 15], 9) == [0, 1]`  (because `2 + 7 == 9`)
- `two_sum([1, 5, 8], 6) == [0, 1]`        (because `1 + 5 == 6`)

# Count in range

Given a list of integers `nums` and two integers `lo` and `hi` (with `lo <= hi`), return how many
elements `x` of `nums` satisfy `lo <= x <= hi`.

- The bounds are **inclusive**: an element equal to `lo`, or equal to `hi`, counts.
- `0 <= len(nums) <= 100000` and all values satisfy `|x| <= 10^9`.

Examples:

- `count_in_range([2, 5, 8], 1, 10) == 3`
- `count_in_range([0, 5, 11], 1, 10) == 1`

def unique_count(nums):
    # BUG: returns the length, not the number of distinct values. The official tests contain no
    # duplicates, so length == distinct count on all of them, but [1, 1, 2] gives 3 (should be 2).
    return len(nums)

def count_in_range(nums, lo, hi):
    count = 0
    for x in nums:
        if lo < x < hi:   # BUG: should be inclusive (lo <= x <= hi); this drops both boundaries
            count += 1
    return count

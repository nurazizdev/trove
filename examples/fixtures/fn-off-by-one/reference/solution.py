def count_in_range(nums, lo, hi):
    count = 0
    for x in nums:
        if x >= lo and x <= hi:
            count += 1
    return count

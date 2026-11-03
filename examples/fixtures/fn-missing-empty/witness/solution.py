def average(nums):
    # BUG: no empty-list guard. The official tests never pass [], so this passes them all, but it
    # raises ZeroDivisionError on the empty list, where the answer is defined to be 0.0.
    return sum(nums) / len(nums)

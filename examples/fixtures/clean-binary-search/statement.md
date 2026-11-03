# Binary search

The first line contains an integer `n` (`0 <= n <= 1000`). The second line contains `n` integers
`a_1 ... a_n` sorted in non-decreasing order (`-10^9 <= a_i <= 10^9`); for `n = 0` the second line is
empty. The third line contains the integer `target` (`-10^9 <= target <= 10^9`).

If `target` occurs in the array, print the **smallest 0-based index** at which it occurs; otherwise
print `-1`.

```
5
1 3 5 7 9
5
```
→ `2`

```
5
1 3 5 7 9
4
```
→ `-1`

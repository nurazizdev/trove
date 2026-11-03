# Any index of the maximum

The first line contains an integer `n` (`1 <= n <= 1000`). The second line contains `n` integers
`a_1 ... a_n` (`-10^9 <= a_i <= 10^9`).

Print **any** 1-based index `i` (`1 <= i <= n`) such that `a_i` is equal to the maximum value in the
array. If several positions hold the maximum, any one of them is accepted.

```
5
3 1 4 1 5
```
→ `5` (the maximum `5` is at position 5)

```
4
7 7 2 1
```
→ `1` or `2` (the maximum `7` is at positions 1 and 2)

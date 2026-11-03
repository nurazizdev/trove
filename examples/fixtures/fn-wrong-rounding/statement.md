# Round half up

Return `x` rounded to the nearest integer, where a tie (a fractional part of exactly `.5`) rounds
toward **positive infinity**.

- Tie rule: `2.5 -> 3`, `3.5 -> 4`, `-2.5 -> -2` (always the next integer up, never to even).
- Non-tie values round to the nearer integer as usual: `2.3 -> 2`, `2.7 -> 3`.
- `x` is a finite number with `|x| <= 10^9`. The result is an `int`.

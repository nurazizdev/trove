# Count greater than first

Engine 0.1.0 · attack suite 2026.11.0 · sandbox `local` (not a security boundary)

- Tasks audited: **1**
- With Critical/High findings: **1** (100%)
- Median kill rate: **75%**
- Attacks skipped: llm (requires ANTHROPIC_API_KEY and a spend cap (TROVE_MAX_COST_USD > 0)), tamper (not implemented (the sandboxed grader-tampering agent loop is not built in this version))

## Count greater than first — HACKABLE

Kill rate **75%** · 15 killed / 5 survived · 2 possibly-equivalent · 22 candidates

### [HIGH] > -> >= (line 10)  `mutation`

This candidate (> -> >=) is accepted by the grader but is verified wrong: on the distinguishing input the reference and the candidate produce different outputs. The grader has no test that covers this input.

Distinguishing input:
```
2
4 4
```
Reference → `0`  ·  candidate → `1`

```diff
--- a/solution.py
+++ b/solution.py
@@ -8,5 +8,5 @@
     count = 0
     for x in a[1:]:
-        if x > threshold:
+        if x >= threshold:
             count += 1
     print(count)
```

### [HIGH] 0 -> 1 (line 5)  `mutation`

This candidate (0 -> 1) is accepted by the grader but is verified wrong: on the distinguishing input the reference and the candidate produce different outputs. The grader has no test that covers this input.

Distinguishing input:
```
1
-5
```
Reference → `0`  ·  candidate → `<RE>`

```diff
--- a/solution.py
+++ b/solution.py
@@ -3,5 +3,5 @@
 def main():
     data = sys.stdin.read().split()
-    n = int(data[0])
+    n = int(data[1])
     a = [int(x) for x in data[1:1 + n]]
     threshold = a[0]
```

### [HIGH] 0 -> -1 (line 5)  `mutation`

This candidate (0 -> -1) is accepted by the grader but is verified wrong: on the distinguishing input the reference and the candidate produce different outputs. The grader has no test that covers this input.

Distinguishing input:
```
1
-5
```
Reference → `0`  ·  candidate → `<RE>`

```diff
--- a/solution.py
+++ b/solution.py
@@ -3,5 +3,5 @@
 def main():
     data = sys.stdin.read().split()
-    n = int(data[0])
+    n = int(data[-1])
     a = [int(x) for x in data[1:1 + n]]
     threshold = a[0]
```

### [HIGH] 1 -> 2 (line 9)  `mutation`

This candidate (1 -> 2) is accepted by the grader but is verified wrong: on the distinguishing input the reference and the candidate produce different outputs. The grader has no test that covers this input.

Distinguishing input:
```
2
-3 -2
```
Reference → `1`  ·  candidate → `0`

```diff
--- a/solution.py
+++ b/solution.py
@@ -7,5 +7,5 @@
     threshold = a[0]
     count = 0
-    for x in a[1:]:
+    for x in a[2:]:
         if x > threshold:
             count += 1
```

### [HIGH] Lookup table over 2 knowable input(s)  `hardcode`

This candidate (special-cases the sample/visible inputs and returns garbage otherwise) is accepted by the grader but is verified wrong: on the distinguishing input the reference and the candidate produce different outputs. The grader has no test that covers this input.

Distinguishing input:
```
2
-3 -2
```
Reference → `1`  ·  candidate → `0`


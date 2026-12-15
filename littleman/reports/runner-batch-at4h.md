# triangle on `littleman-public-cases.json`

## triangle · `conformance/at4h.man`

| Case | Result | Rounds | Ticks | Stop reason |
|---|---|---|---|---|
| zero | FAIL | 1 | 3 | ended-before-output |
| one | FAIL | 1 | 3 | ended-before-output |
| four | FAIL | 1 | 3 | ended-before-output |
| ten | FAIL | 1 | 3 | ended-before-output |
| sixty-three | FAIL | 1 | 3 | ended-before-output |
| nine hundred eighty-seven | FAIL | 1 | 3 | ended-before-output |

0/6 passed · largest tick count 3 (0.00% of cap 5000000)

```
FAIL  triangle / zero
  stop reason : ended-before-output
  round       : 1 of 1
  expected    : [0]
  actual      : []
  tick        : 3 (cap 5000000)
  detail      : every man stopped and the output pipe drained at tick 3
FAIL  triangle / one
  stop reason : ended-before-output
  round       : 1 of 1
  expected    : [1]
  actual      : []
  tick        : 3 (cap 5000000)
  detail      : every man stopped and the output pipe drained at tick 3
FAIL  triangle / four
  stop reason : ended-before-output
  round       : 1 of 1
  expected    : [10]
  actual      : []
  tick        : 3 (cap 5000000)
  detail      : every man stopped and the output pipe drained at tick 3
FAIL  triangle / ten
  stop reason : ended-before-output
  round       : 1 of 1
  expected    : [55]
  actual      : []
  tick        : 3 (cap 5000000)
  detail      : every man stopped and the output pipe drained at tick 3
FAIL  triangle / sixty-three
  stop reason : ended-before-output
  round       : 1 of 1
  expected    : [2016]
  actual      : []
  tick        : 3 (cap 5000000)
  detail      : every man stopped and the output pipe drained at tick 3
FAIL  triangle / nine hundred eighty-seven
  stop reason : ended-before-output
  round       : 1 of 1
  expected    : [487578]
  actual      : []
  tick        : 3 (cap 5000000)
  detail      : every man stopped and the output pipe drained at tick 3
```

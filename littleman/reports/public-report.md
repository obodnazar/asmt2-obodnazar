# Public test report

Cases file: `littleman-public-cases.json` · tick cap 5000000

| Task | Board | Passed | Largest tick count |
|---|---|---|---|
| triangle | `boards/triangle.man` | 6/6 | 13 |
| reverse-a-list | `boards/reverse-a-list.man` | 8/8 | 5878 |
| memory | `boards/memory.man` | 7/7 | 116214 |
| matmul | `boards/matmul.man` | 7/7 | 505899 |

## triangle · `boards/triangle.man`

| Case | Result | Rounds | Ticks | Stop reason |
|---|---|---|---|---|
| zero | PASS | 1 | 13 | pass |
| one | PASS | 1 | 13 | pass |
| four | PASS | 1 | 13 | pass |
| ten | PASS | 1 | 13 | pass |
| sixty-three | PASS | 1 | 13 | pass |
| nine hundred eighty-seven | PASS | 1 | 13 | pass |

6/6 passed · largest tick count 13 (0.00% of cap 5000000)

## reverse-a-list · `boards/reverse-a-list.man`

| Case | Result | Rounds | Ticks | Stop reason |
|---|---|---|---|---|
| warm up | PASS | 3 | 498 | pass |
| a single list | PASS | 1 | 708 | pass |
| mixed sizes | PASS | 2 | 828 | pass |
| repeats and palindromes | PASS | 3 | 1442 | pass |
| extreme values | PASS | 2 | 626 | pass |
| singletons | PASS | 3 | 230 | pass |
| climbing lengths | PASS | 3 | 2478 | pass |
| full size | PASS | 3 | 5878 | pass |

8/8 passed · largest tick count 5878 (0.12% of cap 5000000)

## memory · `boards/memory.man`

| Case | Result | Rounds | Ticks | Stop reason |
|---|---|---|---|---|
| fresh cell reads zero | PASS | 1 | 910 | pass |
| write then read | PASS | 1 | 1870 | pass |
| overwrite | PASS | 1 | 4638 | pass |
| boundary addresses and values | PASS | 1 | 4998 | pass |
| write zero, trailing write | PASS | 1 | 4670 | pass |
| reads only | PASS | 1 | 5390 | pass |
| interleaved cells | PASS | 1 | 116214 | pass |

7/7 passed · largest tick count 116214 (2.32% of cap 5000000)

## matmul · `boards/matmul.man`

| Case | Result | Rounds | Ticks | Stop reason |
|---|---|---|---|---|
| 2x2 warm up | PASS | 1 | 3179 | pass |
| non-square 2x3x2 | PASS | 1 | 4315 | pass |
| identity | PASS | 1 | 14091 | pass |
| 16x16x16 full size | PASS | 1 | 505899 | pass |
| skinny 16x2x16 | PASS | 1 | 87699 | pass |
| negative heavy | PASS | 1 | 23663 | pass |
| max magnitude 7x5x9 | PASS | 1 | 51393 | pass |

7/7 passed · largest tick count 505899 (10.12% of cap 5000000)


# Climb the Ladder, Then Guess

![make.fun](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)
![rank](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/linjiangyu52-coder/futoshiki-ladder-rungs/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989/linjiangyu52-coder/futoshiki-ladder-rungs/reward.svg)

A Futoshiki solver in pure Python, built for make.fun's
[Futoshiki Blitz: Fastest Inequality Grid Solver](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989)
bounty: least total CPU time wins.

`main.py` reads a batch of puzzles (T up to 32, N from 4 to 8) from
`/input/<id>.in` and writes the solved grids to `/output/<id>.out`.
Run locally with no `/input`, it reads stdin instead:

```sh
printf '1\n4 6\n0 0 0 0\n3 0 0 0\n4 0 0 0\n0 0 0 0\n0 0 0 1\n0 1 0 2\n0 2 0 3\n1 2 1 3\n2 3 2 2\n3 1 3 0\n' | python3 main.py
# 1 2 3 4
# 3 4 1 2
# 4 3 2 1
# 2 1 4 3
```

## How it is fast

- **Ladder bounds first.** The longest chain of `<` signs through a cell
  fixes its rung range before any search: two cells forced below it mean
  it is at least 3, two forced above mean at most N−2. Domains start as
  bitmasks already cut to that range.
- **Arc pruning.** For `a < b`, only values of `a` below `b`'s current
  maximum and values of `b` above `a`'s current minimum survive; a queue
  re-checks only the neighbours of cells that just shrank.
- **Peer removal.** A settled cell's value leaves its row and column.
- **Hidden singles by bitmask fold.** A value with exactly one home in a
  row or column settles that cell; the seen-once/seen-twice fold finds
  every hidden single in a unit with a handful of integer ops.
- **MRV guessing last.** Search branches on the cell with the fewest
  candidates left, ties broken toward the most inequality signs.

Verified byte-exact against all three public examples (including the
31-puzzle practice batch), and against an independent checker on 32
random sparse 8×8 puzzles, which solve in about 0.13 s total locally.

## License

MIT — see [LICENSE](LICENSE).

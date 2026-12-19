"""Futoshiki solver: climb the inequality ladder, then guess.

Every cell gets a rung range from the longest chain of '<' signs running
through it: a cell with two cells forced below it can be no smaller than 3,
a cell with two forced above it no larger than N-2.  Those ladder bounds
seed bitmask domains.  Three cheap rules then shrink the domains before
any guessing:

* arc pruning -- a < b keeps only values of a below b's current maximum,
  and only values of b above a's current minimum;
* peer removal -- a settled cell's value leaves its row and column;
* hidden singles -- a value with exactly one home in a row or column
  settles that cell, found for a whole unit with two bitmask folds
  (seen-once / seen-twice) instead of counting value by value.

Whatever propagation cannot settle, a minimum-remaining-values search
branches on, breaking ties toward the cell carrying the most inequality
signs, since settling it prunes the most neighbours.
"""

import os
import sys
from collections import deque


def ladder_bounds(n, edges):
    """Longest-chain floor/ceiling for each cell from the inequality DAG."""
    m = n * n
    below = [[] for _ in range(m)]   # cells forced smaller than i
    above = [[] for _ in range(m)]   # cells forced larger than i
    indeg = [0] * m
    for a, b in edges:               # a < b
        below[b].append(a)
        above[a].append(b)
        indeg[b] += 1
    order = []
    ready = deque(i for i in range(m) if indeg[i] == 0)
    while ready:
        i = ready.popleft()
        order.append(i)
        for j in above[i]:
            indeg[j] -= 1
            if indeg[j] == 0:
                ready.append(j)
    floor = [1] * m
    for i in order:
        f = floor[i] + 1
        for j in above[i]:
            if floor[j] < f:
                floor[j] = f
    ceil = [n] * m
    for i in reversed(order):
        c = ceil[i] - 1
        for j in below[i]:
            if ceil[j] > c:
                ceil[j] = c
    return floor, ceil


class Solver:
    def __init__(self, n, grid, edges):
        self.n = n
        m = n * n
        self.peers = []
        for r in range(n):
            for c in range(n):
                ps = [r * n + cc for cc in range(n) if cc != c]
                ps += [rr * n + c for rr in range(n) if rr != r]
                self.peers.append(ps)
        self.units = ([[r * n + c for c in range(n)] for r in range(n)]
                      + [[r * n + c for r in range(n)] for c in range(n)])
        # arcs[i] = [(j, True)] meaning i < j, [(j, False)] meaning i > j
        self.arcs = [[] for _ in range(m)]
        for a, b in edges:
            self.arcs[a].append((b, True))
            self.arcs[b].append((a, False))
        self.degree = [len(a) for a in self.arcs]
        # lt[k]: bits for values < k ; gt[k]: bits for values > k
        self.lt = [sum(1 << v for v in range(1, k)) for k in range(n + 2)]
        self.gt = [sum(1 << v for v in range(k + 1, n + 1)) for k in range(n + 2)]
        floor, ceil = ladder_bounds(n, edges)
        dom = []
        for i in range(m):
            if grid[i]:
                dom.append(1 << grid[i])
            else:
                mask = 0
                for v in range(floor[i], ceil[i] + 1):
                    mask |= 1 << v
                dom.append(mask)
        self.dom0 = dom

    def propagate(self, dom, queue):
        """Shrink domains in place; queue holds cells that just changed."""
        peers, arcs, lt, gt = self.peers, self.arcs, self.lt, self.gt
        in_q = [False] * len(dom)
        for i in queue:
            in_q[i] = True
        head = 0
        while head < len(queue):
            i = queue[head]
            head += 1
            in_q[i] = False
            d = dom[i]
            if d == 0:
                return False
            if d & (d - 1) == 0:            # settled: peers lose this value
                keep = ~d
                for p in peers[i]:
                    nd = dom[p] & keep
                    if nd != dom[p]:
                        if nd == 0:
                            return False
                        dom[p] = nd
                        if not in_q[p]:
                            in_q[p] = True
                            queue.append(p)
            lo = (d & -d).bit_length() - 1   # smallest candidate
            hi = d.bit_length() - 1          # largest candidate
            for j, i_is_less in arcs[i]:
                # i < j  ->  j > lo(i) ;  i > j  ->  j < hi(i)
                nd = dom[j] & (gt[lo] if i_is_less else lt[hi])
                if nd != dom[j]:
                    if nd == 0:
                        return False
                    dom[j] = nd
                    if not in_q[j]:
                        in_q[j] = True
                        queue.append(j)
        return True

    def hidden_singles(self, dom):
        """Settle cells that are the only home of some value in a unit.

        Returns the list of newly settled cells, or None on contradiction
        (a value with no home left in some row or column).
        """
        full = (1 << (self.n + 1)) - 2
        settled = []
        for unit in self.units:
            once = twice = 0
            for i in unit:
                d = dom[i]
                twice |= once & d
                once |= d
            if once != full:
                return None
            hidden = once & ~twice
            if not hidden:
                continue
            for i in unit:
                hit = dom[i] & hidden
                if hit and dom[i] != hit:
                    if hit & (hit - 1):
                        return None     # two hidden values, one cell
                    dom[i] = hit
                    settled.append(i)
        return settled

    def settle(self, dom, queue):
        """Propagate, then alternate hidden singles and propagation."""
        if not self.propagate(dom, queue):
            return False
        while True:
            newly = self.hidden_singles(dom)
            if newly is None:
                return False
            if not newly:
                return True
            if not self.propagate(dom, newly):
                return False

    def search(self, dom):
        # MRV, ties broken by inequality degree
        best, best_key = -1, None
        for i, d in enumerate(dom):
            s = d.bit_count()
            if s > 1:
                key = (s, -self.degree[i])
                if best_key is None or key < best_key:
                    best, best_key = i, key
        if best < 0:
            return dom
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            nd = dom[:]
            nd[best] = bit
            if self.settle(nd, [best]):
                solved = self.search(nd)
                if solved is not None:
                    return solved
        return None

    def solve(self):
        dom = self.dom0[:]
        if not self.settle(dom, list(range(len(dom)))):
            return None
        solved = self.search(dom)
        if solved is None:
            return None
        n = self.n
        return [[solved[r * n + c].bit_length() - 1 for c in range(n)]
                for r in range(n)]


def solve_batch(nums):
    it = iter(nums)
    t = next(it, 0)
    out_lines = []
    for _ in range(t):
        n = next(it)
        k = next(it)
        grid = [next(it) for _ in range(n * n)]
        edges = []
        for _ in range(k):
            r1, c1, r2, c2 = next(it), next(it), next(it), next(it)
            edges.append((r1 * n + c1, r2 * n + c2))
        solved = Solver(n, grid, edges).solve()
        for row in solved:
            out_lines.append(" ".join(map(str, row)))
    return "\n".join(out_lines) + ("\n" if out_lines else "")


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = None
    try:
        for fn in sorted(os.listdir(in_dir)):
            if fn.endswith(".in"):
                name = fn
                break
    except OSError:
        name = None
    if name is None:
        data = sys.stdin.buffer.read()
        sys.stdout.write(solve_batch(map(int, data.split())))
        return
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()
    result = solve_batch(map(int, data.split()))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as fh:
        fh.write(result)


if __name__ == "__main__":
    main()

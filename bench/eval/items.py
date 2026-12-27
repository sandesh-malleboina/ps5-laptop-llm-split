#!/usr/bin/env python3
"""Test items for comparing the local model with other models.
Logic items have one checked answer; coding items are run against hidden tests in a sandbox.
  items.py --selfcheck    verify the reference answers and that the reference solutions pass the tests
  items.py --questions    print the question sheet (what every model is given)
"""
import itertools, json, os, re, subprocess, sys, tempfile, textwrap

FMT = "\n\nThink it through, then give the final result on the last line in exactly this form:\nANSWER: <your answer>"

LOGIC = [
 dict(id="L01", q="A tank holds 2,400 litres. Pipe A alone fills it in 6 hours, pipe B alone in 4 hours, and a drain alone empties a full tank in 12 hours. All three are opened on an empty tank. After 1.5 hours pipe B is closed; A and the drain stay open. How many minutes after the start is the tank full?", a="450"),
 dict(id="L02", q="A farmer has a wolf, a goat and a cabbage on the left bank of a river. His boat is big: it carries the farmer together with all three of them at once. What is the minimum number of river crossings needed to get everything to the right bank?", a="1"),
 dict(id="L03", q="Three people, A, B and C. Each is either a knight (every statement true) or a knave (every statement false).\nA says: \"B and C are both knaves.\"\nB says: \"A is a knave or C is a knight.\"\nC says: \"A and B are of different types.\"\nWho is a knight? Answer with the three letters in order, each followed by K or N, for example AKBNCN.", a=None),
 dict(id="L04", q="Five runners A, B, C, D, E finish a race with no ties.\n- A finished before B but after C.\n- D finished neither first nor last.\n- E finished immediately after B.\n- Exactly one runner finished between C and A.\nWho finished third? Answer with one letter.", a=None),
 dict(id="L05", q="Two fair six-sided dice are rolled. Given that the product of the two numbers is even, what is the probability that their sum is 8? Answer as a reduced fraction.", a="1/9"),
 dict(id="L06", q="What is the remainder when 7^2026 is divided by 100?", a="49"),
 dict(id="L07", q="How many strings of length 6 over the alphabet {A, B, C} have no two adjacent characters equal and also have the same first and last character?", a="30"),
 dict(id="L08", q="What exactly does this Python 3 program print?\n\n```python\ndef f(x, acc=[]):\n    acc.append(x)\n    return sum(acc)\n\nfs = [lambda: i * 2 for i in range(3)]\nprint(f(1), f(2), f(3, []), f(4), [g() for g in fs])\n```\nGive the printed line exactly.", a=None),
 dict(id="L09", q="What exactly does this Python 3 program print?\n\n```python\ns = \"abracadabra\"\nd = {}\nfor i, ch in enumerate(s):\n    d.setdefault(ch, []).append(i)\nout = sorted(d.items(), key=lambda kv: (-len(kv[1]), kv[0]))\nprint([(k, v[-1] - v[0]) for k, v in out[:3]])\n```\nGive the printed line exactly.", a=None),
 dict(id="L10", q="If the day before yesterday was two days after Monday, what day of the week is tomorrow?", a="saturday"),
 dict(id="L11", q="A book and a pen cost 21 in total. The book costs 20 more than twice the price of the pen. How much does the pen cost? Answer as a fraction.", a="1/3"),
 dict(id="L12", q="A stack of plates, listed from bottom to top: red, blue, green, yellow. I move the top plate to the bottom of the stack. Then I swap the two middle plates. Then I remove the plate that is now second from the top. List the remaining plates from bottom to top, separated by commas.", a="yellow,blue,green"),
 dict(id="L13", q="Four people must cross a bridge at night with one torch. At most two can cross at a time, anyone crossing needs the torch, and a pair walks at the slower person's pace. Their crossing times are 1, 3, 8 and 12 minutes. What is the minimum total time in minutes for all four to get across?", a=None),
 dict(id="L14", q="For how many positive integers n does n! (n factorial) end in exactly 30 zeros?", a="0"),
 dict(id="L15", q="I am a four-digit number with four different digits. My first digit is twice my last digit. My second digit is one more than my third digit. My digits add up to 21. What number am I?", a=None),
]

def _solve_refs():
    """Fill in the answers that are found by brute force, and assert every stated answer."""
    by = {x["id"]: x for x in LOGIC}
    # L01
    full = 0.0; t = 0
    assert abs((1/6 + 1/4 - 1/12) * 1.5 - 0.5) < 1e-12 and abs(0.5 / (1/6 - 1/12) - 6) < 1e-12 and (1.5 + 6) * 60 == 450
    # L03
    sols = []
    for A, B, C in itertools.product([True, False], repeat=3):
        sa = (not B) and (not C); sb = (not A) or C; sc = A != B
        if sa == A and sb == B and sc == C: sols.append((A, B, C))
    assert len(sols) == 1, sols
    A, B, C = sols[0]; by["L03"]["a"] = "A%sB%sC%s" % tuple("K" if v else "N" for v in (A, B, C))
    # L04
    sols = []
    for p in itertools.permutations("ABCDE"):
        pos = {r: i for i, r in enumerate(p)}
        if pos["C"] < pos["A"] < pos["B"] and pos["D"] not in (0, 4) and pos["E"] == pos["B"] + 1 and abs(pos["C"] - pos["A"]) == 2:
            sols.append(p)
    assert len(sols) == 1, sols
    by["L04"]["a"] = sols[0][2]
    # L05
    ev = [(a, b) for a in range(1, 7) for b in range(1, 7) if (a * b) % 2 == 0]
    assert len(ev) == 27 and sum(1 for a, b in ev if a + b == 8) == 3
    assert pow(7, 2026, 100) == 49                                                        # L06
    n = sum(1 for s in itertools.product("ABC", repeat=6) if all(s[i] != s[i+1] for i in range(5)) and s[0] == s[5])
    assert n == 30, n                                                                     # L07
    import io, contextlib
    for iid in ("L08", "L09"):
        code = re.search(r"```python\n(.*?)```", by[iid]["q"], re.S).group(1)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): exec(code, {})
        by[iid]["a"] = buf.getvalue().strip()
    # L13: brute-force search over states (set on the far side, torch side)
    import heapq
    times = (1, 3, 8, 12); start = (frozenset(), 0); best = {start: 0}; pq = [(0, 0, start)]; cnt = 0; ans = None
    while pq:
        c, _, (far, torch) = heapq.heappop(pq)
        if len(far) == 4: ans = c; break
        if c > best.get((far, torch), 1e9): continue
        here = [i for i in range(4) if (i in far) == (torch == 1)]
        for k in (1, 2):
            for grp in itertools.combinations(here, k):
                nf = (far | set(grp)) if torch == 0 else (far - set(grp))
                st = (frozenset(nf), 1 - torch); nc = c + max(times[i] for i in grp)
                if nc < best.get(st, 1e9):
                    best[st] = nc; cnt += 1; heapq.heappush(pq, (nc, cnt, st))
    by["L13"]["a"] = str(ans)
    def z(n):
        c = 0
        while n: n //= 5; c += n
        return c
    assert sum(1 for n in range(1, 400) if z(n) == 30) == 0                              # L14
    sols = [n for n in range(1000, 10000) if len(set(str(n))) == 4 and int(str(n)[0]) == 2 * int(str(n)[3])
            and int(str(n)[1]) == int(str(n)[2]) + 1 and sum(map(int, str(n))) == 21]
    assert len(sols) == 1, sols
    by["L15"]["a"] = str(sols[0])
    assert by["L13"]["a"] == "22", by["L13"]["a"]
_solve_refs()

def norm(s):
    return re.sub(r"[\s\"'`.*]", "", s.lower())

def final_answer(text):
    m = re.findall(r"ANSWER:\s*(.+)", text or "")
    return m[-1].strip() if m else ""

def check_logic(item, text):
    got = final_answer(text); want = item["a"]
    g, w = norm(got), norm(want)
    if item["id"] in ("L08", "L09"):
        return re.sub(r"\s", "", got.strip("`")) == re.sub(r"\s", "", want)
    if item["id"] == "L11":
        return g in ("1/3",) or g.startswith("0.33") or g.startswith("1/3")
    if item["id"] == "L12":
        return re.sub(r"[^a-z,]", "", got.lower()) == w
    if item["id"] == "L14":
        return g in ("0", "none", "zero")
    return g == w or g.rstrip("minutes") == w

# ---------------------------------------------------------------- coding tasks
CODE = [
 dict(id="C01", q="Write a Python function `merge_k_sorted(lists)` that takes a list of sorted lists of integers and returns one sorted list with all elements.",
  ref="import heapq\ndef merge_k_sorted(lists):\n    return list(heapq.merge(*lists))\n",
  test="""
import random
random.seed(1)
assert merge_k_sorted([]) == [] and merge_k_sorted([[], []]) == []
for _ in range(200):
    ls = [sorted(random.randint(-50, 50) for _ in range(random.randint(0, 12))) for _ in range(random.randint(0, 6))]
    assert merge_k_sorted([l[:] for l in ls]) == sorted(x for l in ls for x in l)
"""),
 dict(id="C02", q="Write a Python function `min_window(s, t)` that returns the shortest substring of `s` that contains every character of `t`, counting repeats (if `t` has two 'a', the window needs two 'a'). Return \"\" if there is none. If several windows have the minimal length, return the leftmost.",
  ref="""
from collections import Counter
def min_window(s, t):
    if not t or not s: return ""
    need = Counter(t); missing = len(t); best = (None, None); i = 0
    for j, ch in enumerate(s):
        if need[ch] > 0: missing -= 1
        need[ch] -= 1
        if missing == 0:
            while need[s[i]] < 0:
                need[s[i]] += 1; i += 1
            if best[0] is None or j - i < best[1] - best[0]: best = (i, j)
            need[s[i]] += 1; missing += 1; i += 1
    return "" if best[0] is None else s[best[0]:best[1] + 1]
""",
  test="""
import random
from collections import Counter
random.seed(2)
def brute(s, t):
    need = Counter(t); best = ""
    for L in range(len(t), len(s) + 1):
        for i in range(len(s) - L + 1):
            w = Counter(s[i:i+L])
            if all(w[c] >= n for c, n in need.items()): return s[i:i+L]
    return ""
assert min_window("ADOBECODEBANC", "ABC") == "BANC"
assert min_window("a", "aa") == "" and min_window("aa", "aa") == "aa"
for _ in range(300):
    s = "".join(random.choice("abcd") for _ in range(random.randint(0, 14)))
    t = "".join(random.choice("abcd") for _ in range(random.randint(1, 4)))
    assert min_window(s, t) == brute(s, t), (s, t, min_window(s, t), brute(s, t))
"""),
 dict(id="C03", q="Write a Python function `eval_expr(s)` that evaluates an arithmetic expression given as a string and returns a float. It must support decimal numbers, the binary operators + - * /, unary minus, parentheses, and spaces, with the usual precedence. Division is true division. Do not use eval, exec, ast or any parsing library.",
  ref="""
def eval_expr(s):
    s = s.replace(" ", ""); pos = 0
    def expr():
        nonlocal pos
        v = term()
        while pos < len(s) and s[pos] in "+-":
            op = s[pos]; pos += 1; r = term(); v = v + r if op == "+" else v - r
        return v
    def term():
        nonlocal pos
        v = factor()
        while pos < len(s) and s[pos] in "*/":
            op = s[pos]; pos += 1; r = factor(); v = v * r if op == "*" else v / r
        return v
    def factor():
        nonlocal pos
        if s[pos] == "-": pos += 1; return -factor()
        if s[pos] == "+": pos += 1; return factor()
        if s[pos] == "(":
            pos += 1; v = expr(); pos += 1; return v
        st = pos
        while pos < len(s) and (s[pos].isdigit() or s[pos] == "."): pos += 1
        return float(s[st:pos])
    return float(expr())
""",
  test="""
import random, inspect
random.seed(3)
src = inspect.getsource(eval_expr)
assert "eval(" not in src.replace("eval_expr(", "") and "exec(" not in src and "import ast" not in src, "used eval/exec/ast"
def gen(d=0):
    r = random.random()
    if d > 3 or r < 0.3:
        return random.choice(["3", "7", "12", "2.5", "0.5", "40", "9"])
    if r < 0.45: return "-" + gen(d + 1)
    if r < 0.6: return "(" + gen(d + 1) + ")"
    return gen(d + 1) + random.choice([" + ", " - ", " * ", " / ", "*", "-"]) + gen(d + 1)
assert abs(eval_expr("2 + 3 * 4") - 14) < 1e-9 and abs(eval_expr("-(2 + 3) * -4") - 20) < 1e-9
assert abs(eval_expr("10 / 4") - 2.5) < 1e-9 and abs(eval_expr("2 - -3") - 5) < 1e-9
n = 0
while n < 300:
    e = gen()
    try: want = eval(e)
    except ZeroDivisionError: continue
    got = eval_expr(e)
    assert abs(got - want) <= 1e-6 * max(1, abs(want)), (e, got, want)
    n += 1
"""),
 dict(id="C04", q="Write a Python class `LRUCache` with `__init__(self, capacity)`, `get(self, key)` (returns the value, or -1 if the key is absent) and `put(self, key, value)`. When the cache is over capacity, the least recently used key is evicted. Both `get` and `put` count as use. Both must run in O(1) average time.",
  ref="""
from collections import OrderedDict
class LRUCache:
    def __init__(self, capacity): self.c = capacity; self.d = OrderedDict()
    def get(self, key):
        if key not in self.d: return -1
        self.d.move_to_end(key); return self.d[key]
    def put(self, key, value):
        if key in self.d: self.d.move_to_end(key)
        self.d[key] = value
        if len(self.d) > self.c: self.d.popitem(last=False)
""",
  test="""
import random, time
random.seed(4)
for cap in (1, 2, 3, 7):
    c = LRUCache(cap); order = []; vals = {}
    for _ in range(3000):
        k = random.randint(0, 9)
        if random.random() < 0.5:
            want = vals.get(k, -1)
            if k in vals: order.remove(k); order.append(k)
            assert c.get(k) == want, (cap, k)
        else:
            v = random.randint(0, 999)
            if k in vals: order.remove(k)
            vals[k] = v; order.append(k)
            if len(order) > cap: del vals[order.pop(0)]
            c.put(k, v)
c = LRUCache(1000); t = time.time()
for i in range(300000): c.put(i, i); c.get(i - 500)
assert time.time() - t < 6, "too slow"
"""),
 dict(id="C05", q="Write a Python function `topo_sort(n, edges)` for a directed graph with nodes 0..n-1, where each edge `(a, b)` means a must come before b. Return a list with every node exactly once in a valid order, or `None` if the graph has a cycle.",
  ref="""
from collections import deque
def topo_sort(n, edges):
    adj = [[] for _ in range(n)]; ind = [0] * n
    for a, b in edges: adj[a].append(b); ind[b] += 1
    q = deque(i for i in range(n) if ind[i] == 0); out = []
    while q:
        u = q.popleft(); out.append(u)
        for v in adj[u]:
            ind[v] -= 1
            if ind[v] == 0: q.append(v)
    return out if len(out) == n else None
""",
  test="""
import random
random.seed(5)
def has_cycle(n, edges):
    adj = [[] for _ in range(n)]
    for a, b in edges: adj[a].append(b)
    state = [0] * n
    def dfs(u):
        state[u] = 1
        for v in adj[u]:
            if state[v] == 1 or (state[v] == 0 and dfs(v)): return True
        state[u] = 2; return False
    return any(state[i] == 0 and dfs(i) for i in range(n))
assert topo_sort(0, []) == [] and topo_sort(1, [(0, 0)]) is None
for _ in range(400):
    n = random.randint(1, 9)
    edges = [(random.randrange(n), random.randrange(n)) for _ in range(random.randint(0, 12))]
    r = topo_sort(n, list(edges))
    if has_cycle(n, edges): assert r is None, (n, edges, r)
    else:
        assert r is not None and sorted(r) == list(range(n)), (n, edges, r)
        pos = {v: i for i, v in enumerate(r)}
        assert all(pos[a] < pos[b] for a, b in edges), (n, edges, r)
"""),
 dict(id="C06", q="Write a Python function `lis_length(nums)` that returns the length of the longest strictly increasing subsequence of the list of integers `nums`. It must handle 200,000 elements in a few seconds.",
  ref="import bisect\ndef lis_length(nums):\n    t = []\n    for x in nums:\n        i = bisect.bisect_left(t, x)\n        if i == len(t): t.append(x)\n        else: t[i] = x\n    return len(t)\n",
  test="""
import random, time
random.seed(6)
def brute(a):
    best = [1] * len(a)
    for i in range(len(a)):
        for j in range(i):
            if a[j] < a[i]: best[i] = max(best[i], best[j] + 1)
    return max(best, default=0)
assert lis_length([]) == 0 and lis_length([5, 5, 5]) == 1 and lis_length([10, 9, 2, 5, 3, 7, 101, 18]) == 4
for _ in range(300):
    a = [random.randint(0, 15) for _ in range(random.randint(0, 25))]
    assert lis_length(a[:]) == brute(a), a
big = [random.randint(0, 10**9) for _ in range(200000)]; t = time.time(); lis_length(big)
assert time.time() - t < 8, "too slow"
"""),
 dict(id="C07", q="Write a Python function `parse_duration(s)` that converts a string such as \"1h30m15s\" to a number of seconds (int). Units are d, h, m, s. Rules: at least one part; each unit at most once; units must appear in the order d, h, m, s; each number is one or more digits with no sign; no spaces or other characters. Raise `ValueError` for anything that breaks the rules. Examples: \"90s\" -> 90, \"2d\" -> 172800, \"1h30m\" -> 5400.",
  ref="""
import re
def parse_duration(s):
    m = re.fullmatch(r"(?:(\\d+)d)?(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?", s) if isinstance(s, str) else None
    if not m or not s: raise ValueError(s)
    d, h, mi, se = (int(x) if x else 0 for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se
""",
  test="""
for s, want in [("90s", 90), ("2d", 172800), ("1h30m", 5400), ("1h30m15s", 5415), ("0s", 0), ("1d1h1m1s", 90061), ("007m", 420), ("12h5s", 43205)]:
    assert parse_duration(s) == want, (s, parse_duration(s))
for bad in ["", "1m1h", "5", "1h1h", "1.5h", "-1h", " 1h", "1h ", "h", "1x", "1H", "1h30", "s1", "1d-2h", "+1s"]:
    try:
        r = parse_duration(bad)
    except ValueError:
        continue
    raise AssertionError("no ValueError for %r (got %r)" % (bad, r))
"""),
 dict(id="C08", q="This function is meant to behave exactly like Python's `bisect.bisect_left(a, x)` on a sorted list (return the leftmost index where x can be inserted to keep the list sorted), but it has bugs. Give the corrected function, keeping the name `bisect_left` and not importing anything.\n\n```python\ndef bisect_left(a, x):\n    lo, hi = 0, len(a) - 1\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if a[mid] <= x:\n            lo = mid + 1\n        else:\n            hi = mid\n    return lo\n```",
  ref="def bisect_left(a, x):\n    lo, hi = 0, len(a)\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if a[mid] < x: lo = mid + 1\n        else: hi = mid\n    return lo\n",
  test="""
import random, bisect as _b, inspect
random.seed(8)
assert "import" not in inspect.getsource(bisect_left), "imported something"
for _ in range(2000):
    a = sorted(random.randint(0, 12) for _ in range(random.randint(0, 10))); x = random.randint(-1, 13)
    assert bisect_left(a, x) == _b.bisect_left(a, x), (a, x, bisect_left(a, x))
"""),
 dict(id="C09", q="Write a Python function `next_permutation(nums)` that rearranges the list `nums` in place into the next permutation in lexicographic order. If `nums` is already the last permutation, rearrange it into the first (sorted ascending). The list may contain duplicates. Return None.",
  ref="""
def next_permutation(nums):
    i = len(nums) - 2
    while i >= 0 and nums[i] >= nums[i + 1]: i -= 1
    if i >= 0:
        j = len(nums) - 1
        while nums[j] <= nums[i]: j -= 1
        nums[i], nums[j] = nums[j], nums[i]
    nums[i + 1:] = reversed(nums[i + 1:])
""",
  test="""
import random, itertools
random.seed(9)
for _ in range(400):
    a = [random.randint(0, 3) for _ in range(random.randint(0, 6))]
    perms = sorted(set(itertools.permutations(a)))
    cur = list(a); idx = perms.index(tuple(a)) if perms else 0
    r = next_permutation(cur)
    want = list(perms[(idx + 1) % len(perms)]) if perms else []
    assert r is None and cur == want, (a, cur, want)
"""),
 dict(id="C10", q="Write a Python function `regex_match(s, p)` that returns True if the whole string `s` matches the pattern `p`. The pattern supports lowercase letters, '.' (any single character) and '*' (zero or more of the preceding element). Do not use the `re` module.",
  ref="""
from functools import lru_cache
def regex_match(s, p):
    @lru_cache(None)
    def go(i, j):
        if j == len(p): return i == len(s)
        first = i < len(s) and p[j] in (s[i], ".")
        if j + 1 < len(p) and p[j + 1] == "*":
            return go(i, j + 2) or (first and go(i + 1, j))
        return first and go(i + 1, j + 1)
    return go(0, 0)
""",
  test="""
import random, re as _re, inspect
random.seed(10)
src = inspect.getsource(regex_match)
assert "import re" not in src and "re." not in src.replace("regex_match", ""), "used the re module"
def genp():
    out = []
    for _ in range(random.randint(0, 5)):
        out.append(random.choice("ab."));
        if random.random() < 0.4: out.append("*")
    return "".join(out)
assert regex_match("aab", "c*a*b") is True and regex_match("mississippi", "mis*is*p*.") is False and regex_match("", "a*") is True
for _ in range(1500):
    p = genp(); s = "".join(random.choice("ab") for _ in range(random.randint(0, 6)))
    assert bool(regex_match(s, p)) == bool(_re.fullmatch(p, s)), (s, p)
"""),
 dict(id="C11", q="Write a Python function `shortest_path_k(grid, k)`. `grid` is a list of lists with 0 for a free cell and 1 for an obstacle. Starting at the top-left cell, reach the bottom-right cell moving up, down, left or right one cell per step. You may remove at most `k` obstacles along the way (stepping onto an obstacle cell uses one removal). Return the minimum number of steps, or -1 if it cannot be done. The start and end cells are always free.",
  ref="""
from collections import deque
def shortest_path_k(grid, k):
    m, n = len(grid), len(grid[0])
    if m == 1 and n == 1: return 0
    best = [[-1] * n for _ in range(m)]; best[0][0] = k
    q = deque([(0, 0, k, 0)])
    while q:
        r, c, rem, d = q.popleft()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < m and 0 <= nc < n:
                nrem = rem - grid[nr][nc]
                if nrem < 0 or nrem <= best[nr][nc]: continue
                if nr == m - 1 and nc == n - 1: return d + 1
                best[nr][nc] = nrem; q.append((nr, nc, nrem, d + 1))
    return -1
""",
  test="""
import random
from collections import deque
random.seed(11)
def brute(grid, k):
    m, n = len(grid), len(grid[0]); seen = {(0, 0, 0)}; q = deque([(0, 0, 0, 0)])
    while q:
        r, c, used, d = q.popleft()
        if r == m - 1 and c == n - 1: return d
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < m and 0 <= nc < n:
                u = used + grid[nr][nc]
                if u <= k and (nr, nc, u) not in seen:
                    seen.add((nr, nc, u)); q.append((nr, nc, u, d + 1))
    return -1
assert shortest_path_k([[0]], 0) == 0
assert shortest_path_k([[0,0,0],[1,1,0],[0,0,0],[0,1,1],[0,0,0]], 1) == 6
assert shortest_path_k([[0,1,1],[1,1,1],[1,0,0]], 1) == -1
for _ in range(400):
    m, n = random.randint(1, 5), random.randint(1, 5)
    g = [[1 if random.random() < 0.4 else 0 for _ in range(n)] for _ in range(m)]; g[0][0] = g[m-1][n-1] = 0
    k = random.randint(0, 4)
    assert shortest_path_k([row[:] for row in g], k) == brute(g, k), (g, k)
"""),
 dict(id="C12", q="Write a Python class `IntervalSet` that stores a set of integers as intervals. Methods: `add(lo, hi)` adds every integer x with lo <= x < hi; `remove(lo, hi)` removes every integer x with lo <= x < hi; `contains(x)` returns True or False; `intervals()` returns a sorted list of `(lo, hi)` tuples that are disjoint and merged (no two intervals overlap or touch, so (1, 3) and (3, 5) must be reported as (1, 5)). Calls with lo >= hi do nothing.",
  ref="""
class IntervalSet:
    def __init__(self): self.iv = []
    def add(self, lo, hi):
        if lo >= hi: return
        out = []; placed = False
        for a, b in self.iv:
            if b < lo: out.append((a, b))
            elif a > hi:
                if not placed: out.append((lo, hi)); placed = True
                out.append((a, b))
            else: lo, hi = min(lo, a), max(hi, b)
        if not placed: out.append((lo, hi))
        self.iv = out
    def remove(self, lo, hi):
        if lo >= hi: return
        out = []
        for a, b in self.iv:
            if b <= lo or a >= hi: out.append((a, b)); continue
            if a < lo: out.append((a, lo))
            if b > hi: out.append((hi, b))
        self.iv = out
    def contains(self, x): return any(a <= x < b for a, b in self.iv)
    def intervals(self): return list(self.iv)
""",
  test="""
import random
random.seed(12)
for _ in range(150):
    s = IntervalSet(); ref = set()
    for _ in range(40):
        lo = random.randint(-5, 25); hi = lo + random.randint(-2, 8); op = random.random()
        if op < 0.55: s.add(lo, hi); ref |= set(range(lo, hi))
        else: s.remove(lo, hi); ref -= set(range(lo, hi))
        want = [];
        for x in sorted(ref):
            if want and want[-1][1] == x: want[-1][1] = x + 1
            else: want.append([x, x + 1])
        got = s.intervals()
        assert [tuple(i) for i in got] == [tuple(w) for w in want], (got, want)
        for x in range(-8, 36): assert bool(s.contains(x)) == (x in ref), x
"""),
]

def extract_code(text):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text or "", re.S)
    if not blocks: return (text or "").strip()
    defs = [b for b in blocks if re.search(r"^\s*(def|class) ", b, re.M)]
    return (defs or blocks)[-1]

def run_code(code, test, timeout=40):
    """Run candidate code plus its hidden test in a sandbox (no network, read-only filesystem). Returns (ok, message)."""
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "cand.py"), "w").write(code + "\n\n" + textwrap.dedent(test) + "\nprint('TESTS-PASSED')\n")
        cmd = ["python3", "-I", "cand.py"]
        if os.path.exists("/usr/bin/bwrap"):
            cmd = ["bwrap", "--ro-bind", "/", "/", "--tmpfs", "/tmp", "--tmpfs", "/var/home", "--bind", d, d, "--chdir", d,
                   "--unshare-net", "--unshare-pid", "--dev", "/dev", "--proc", "/proc", "--die-with-parent"] + cmd
        try:
            r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "timeout"
        if "TESTS-PASSED" in r.stdout: return True, "pass"
        err = (r.stderr.strip().splitlines() or ["no output"])[-1]
        return False, err[:160]

def question_sheet():
    out = []
    for it in LOGIC: out.append((it["id"], it["q"] + FMT))
    for it in CODE: out.append((it["id"], it["q"] + "\n\nGive the complete code in one ```python block."))
    return out

if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        print("logic reference answers:", {x["id"]: x["a"] for x in LOGIC})
        bad = 0
        for it in CODE:
            ok, msg = run_code(it["ref"], it["test"])
            print(it["id"], "reference solution:", msg); bad += not ok
            ok2, msg2 = run_code("def _nothing(): pass\n", it["test"])
            if ok2: print("   WARNING: test passes without any solution"); bad += 1
        sys.exit(1 if bad else 0)
    if "--questions" in sys.argv:
        for iid, q in question_sheet(): print(f"===== {iid} =====\n{q}\n")

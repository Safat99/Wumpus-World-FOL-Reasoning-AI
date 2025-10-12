# wumpus_fol.py
# Python 3.10+
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Set, Dict, Iterable, Optional
import sys

# ---------------------------
# 1) Puzzle parser (yours, slightly wrapped)
# ---------------------------
@dataclass
class Step:
    x: int
    y: int
    breeze: bool
    stench: bool

class PuzzleParser:
    def __init__(self):
        self.grid_size: int | None = None
        self.num_of_arrows: int = 0
        self.path: list[Step] = []
        self.query: tuple[int, int] | None = None
        self.expected_resolution: str = ""

    def parse_file(self, filepath: str):
        with open(filepath, "r") as f:
            in_path = False
            for raw in f:
                line = raw.strip()
                if not line:
                    continue
                if line.startswith("GRID:"):
                    # "GRID: 20x20"
                    size = line.split(":")[1].strip()
                    self.grid_size = int(size.split("x")[0])
                elif line.startswith("ARROWS:"):
                    self.num_of_arrows = int(line.split(":")[1])
                elif line.startswith("PATH:"):
                    in_path = True
                elif in_path and line.startswith("("):
                    parts = line.replace("(", "").replace(")", "").split()
                    x, y = map(int, parts[0].split(","))
                    b = parts[1].split(":")[1] == "T"
                    s = parts[2].split(":")[1] == "T"
                    self.path.append(Step(x, y, b, s))
                elif line.startswith("QUERY:"):
                    coords = line.split(":")[1].strip().strip("()")
                    self.query = tuple(map(int, coords.split(",")))
                elif line.startswith("RESOLUTION:"):
                    self.expected_resolution = line.split(":")[1].strip()
        return self

# ---------------------------
# 2) Literal, Clause, KB utilities (grounded propositions)
# ---------------------------
@dataclass(frozen=True)
class Literal:
    pred: str        # "Pit" or "Wumpus"
    x: int
    y: int
    neg: bool = False

    def negate(self) -> "Literal":
        return Literal(self.pred, self.x, self.y, not self.neg)

    def __str__(self) -> str:
        return f"{'~' if self.neg else ''}{self.pred}({self.x},{self.y})"

Clause = frozenset[Literal]

def clause_str(c: Clause) -> str:
    if not c:
        return "□"  # empty clause
    return " ∨ ".join(sorted(map(str, c)))

class KnowledgeBaseCNF:
    def __init__(self):
        self.clauses: Set[Clause] = set()
        self.trace: List[str] = []

    def tell_clause(self, lits: Iterable[Literal]):
        c = frozenset(lits)
        if c not in self.clauses:
            self.clauses.add(c)
            self.trace.append(f"[KB] {clause_str(c)}")

    def extend(self, clauses: Iterable[Clause]):
        for c in clauses:
            self.tell_clause(c)

    def all_clauses(self) -> Set[Clause]:
        return set(self.clauses)

# ---------------------------
# 3) World helpers
# ---------------------------
def in_bounds(x: int, y: int, n: int) -> bool:
    return 0 <= x < n and 0 <= y < n

def neighbors4(x: int, y: int, n: int) -> List[Tuple[int,int]]:
    cand = [(x+1,y), (x-1,y), (x,y+1), (x,y-1)]
    return [(i,j) for (i,j) in cand if in_bounds(i,j,n)]

# ---------------------------
# 4) Build CNF from a puzzle (local rules)
# ---------------------------

# def build_kb_from_puzzle(puzzle: PuzzleParser) -> KnowledgeBaseCNF:
#     """
#     Build the CNF knowledge base for the Wumpus World puzzle.
#     Handles single or multiple Wumpus cases robustly and efficiently.
#     """
#     N = puzzle.grid_size or 20
#     kb = KnowledgeBaseCNF()

#     # 1 Collect candidate cells (visited + their neighbors)
#     candidate_cells: Set[tuple[int,int]] = set()
#     for st in puzzle.path:
#         candidate_cells.add((st.x, st.y))
#         for nx, ny in neighbors4(st.x, st.y, N):
#             candidate_cells.add((nx, ny))

#     # 2 Encode visited cells as safe
#     for st in puzzle.path:
#         kb.tell_clause([Literal("Pit", st.x, st.y, True)])       # ¬Pit
#         kb.tell_clause([Literal("Wumpus", st.x, st.y, True)])    # ¬Wumpus

#     # 3 Breeze rules
#     for st in puzzle.path:
#         nbrs = neighbors4(st.x, st.y, N)
#         if st.breeze:
#             # Breeze → at least one Pit nearby
#             kb.tell_clause([Literal("Breeze", st.x, st.y, True)] +
#                            [Literal("Pit", nx, ny, False) for (nx, ny) in nbrs])
#         else:
#             # ¬Breeze → no Pit in neighbors
#             for (nx, ny) in nbrs:
#                 kb.tell_clause([Literal("Pit", nx, ny, True)])

#     # 4 Stench rules (main fix)
#     for st in puzzle.path:
#         nbrs = neighbors4(st.x, st.y, N)
#         if st.stench:
#             # Stench(x,y) → some neighbor has Wumpus
#             kb.tell_clause([Literal("Stench", st.x, st.y, True)] +
#                            [Literal("Wumpus", nx, ny, False) for (nx, ny) in nbrs])
#         else:
#             # ¬Stench(x,y) → no Wumpus in neighbors
#             for (nx, ny) in nbrs:
#                 kb.tell_clause([Literal("Wumpus", nx, ny, True)])

#     # 5 Mutual exclusion: no Pit and Wumpus in same cell
#     for (cx, cy) in candidate_cells:
#         kb.tell_clause([
#             Literal("Pit", cx, cy, True),
#             Literal("Wumpus", cx, cy, True)
#         ])

#     # 6 Wumpus count logic
#     arrows = puzzle.num_of_arrows or 1
#     cand = sorted(candidate_cells)
#     if arrows == 1:
#         # At most one Wumpus globally
#         for i in range(len(cand)):
#             for j in range(i + 1, len(cand)):
#                 (x1, y1) = cand[i]
#                 (x2, y2) = cand[j]
#                 kb.tell_clause([
#                     Literal("Wumpus", x1, y1, True),
#                     Literal("Wumpus", x2, y2, True)
#                 ])
#     else:
#         # Multiple Wumpuses allowed → only ensure not all are in same local zone
#         stench_cells = [(st.x, st.y) for st in puzzle.path if st.stench]
#         for (sx, sy) in stench_cells:
#             nbrs = neighbors4(sx, sy, N)
#             for i in range(len(nbrs)):
#                 for j in range(i + 1, len(nbrs)):
#                     (a, b) = nbrs[i]
#                     (c, d) = nbrs[j]
#                     kb.tell_clause([
#                         Literal("Wumpus", a, b, True),
#                         Literal("Wumpus", c, d, True),
#                         Literal("Stench", sx, sy, True)
#                     ])

#     # 7 At least one Wumpus if any stench seen
#     if any(st.stench for st in puzzle.path):
#         possible_wumpus_cells = []
#         for st in puzzle.path:
#             for (nx, ny) in neighbors4(st.x, st.y, N):
#                 possible_wumpus_cells.append(Literal("Wumpus", nx, ny, False))
#         if possible_wumpus_cells:
#             kb.tell_clause(possible_wumpus_cells)

#     # 8 Overlapping stench intersections → shared Wumpus constraint
#     stench_cells = [(st.x, st.y) for st in puzzle.path if st.stench]
#     for i in range(len(stench_cells)):
#         for j in range(i + 1, len(stench_cells)):
#             (x1, y1) = stench_cells[i]
#             (x2, y2) = stench_cells[j]
#             overlap = set(neighbors4(x1, y1, N)) & set(neighbors4(x2, y2, N))
#             for (ox, oy) in overlap:
#                 kb.tell_clause([
#                     Literal("Stench", x1, y1, True),
#                     Literal("Stench", x2, y2, True),
#                     Literal("Wumpus", ox, oy, False)
#                 ])

#     return kb

def build_kb_from_puzzle(puzzle: PuzzleParser) -> KnowledgeBaseCNF:
    """
    Standard Wumpus World CNF:
      - If Breeze at (x,y):  Pit in SOME neighbor of (x,y)
        Else:                NO Pit in ANY neighbor
      - If Stench at (x,y):  Wumpus in SOME neighbor of (x,y)
        Else:                NO Wumpus in ANY neighbor
      - Visited cells are safe: ~Pit, ~Wumpus
      - Pit and Wumpus cannot share a cell: (~Pit ∨ ~Wumpus) for each candidate
      - If 1 arrow: at-most-one Wumpus globally over candidates
    """
    N = puzzle.grid_size or 20
    kb = KnowledgeBaseCNF()

    # Candidate cells = visited ∪ (their 4-neighbors)
    candidate_cells: Set[tuple[int, int]] = set()
    for st in puzzle.path:
        candidate_cells.add((st.x, st.y))
        for nx, ny in neighbors4(st.x, st.y, N):
            candidate_cells.add((nx, ny))

    # Visited cells are safe
    for st in puzzle.path:
        kb.tell_clause([Literal("Pit", st.x, st.y, True)])       # ~Pit
        kb.tell_clause([Literal("Wumpus", st.x, st.y, True)])    # ~Wumpus

    # Breeze rules (encode the actual observation; no Breeze/Stench atoms in KB)
    for st in puzzle.path:
        nbrs = neighbors4(st.x, st.y, N)
        if st.breeze:
            # Breeze(x,y) -> Pit in SOME neighbor: (Pit(n1) ∨ Pit(n2) ∨ ...)
            kb.tell_clause([Literal("Pit", nx, ny, False) for (nx, ny) in nbrs])
        else:
            # ~Breeze(x,y) -> NO Pit in ANY neighbor: add units ~Pit(n) for all n
            for (nx, ny) in nbrs:
                kb.tell_clause([Literal("Pit", nx, ny, True)])

    # Stench rules
    for st in puzzle.path:
        nbrs = neighbors4(st.x, st.y, N)
        if st.stench:
            # Stench(x,y) -> Wumpus in SOME neighbor
            kb.tell_clause([Literal("Wumpus", nx, ny, False) for (nx, ny) in nbrs])
        else:
            # ~Stench(x,y) -> NO Wumpus in ANY neighbor
            for (nx, ny) in nbrs:
                kb.tell_clause([Literal("Wumpus", nx, ny, True)])

    # Mutual exclusion: a cell can't have both Pit and Wumpus
    for (cx, cy) in candidate_cells:
        kb.tell_clause([Literal("Pit", cx, cy, True),
                        Literal("Wumpus", cx, cy, True)])

    # If exactly one arrow, enforce at-most-one Wumpus globally
    if (puzzle.num_of_arrows or 0) == 1:
        cand = sorted(candidate_cells)
        for i in range(len(cand)):
            for j in range(i + 1, len(cand)):
                (x1, y1) = cand[i]
                (x2, y2) = cand[j]
                kb.tell_clause([Literal("Wumpus", x1, y1, True),
                                Literal("Wumpus", x2, y2, True)])

    return kb

# ---------------------------
# 5) Propositional resolution (with stats)
# ---------------------------
class Resolver:
    def __init__(self):
        self.stats = {"resolutions": 0, "unifications": 0}

    def _complements(self, a: Literal, b: Literal) -> bool:
        # "unification" attempt: same predicate and coords, opposite sign
        self.stats["unifications"] += 1
        return (a.pred == b.pred) and (a.x == b.x) and (a.y == b.y) and (a.neg != b.neg)

    def _resolve_pair(self, c1: Clause, c2: Clause) -> Set[Clause]:
        resolvents: Set[Clause] = set()
        for l1 in c1:
            for l2 in c2:
                if self._complements(l1, l2):
                    self.stats["resolutions"] += 1
                    new_clause = (set(c1) | set(c2)) - {l1, l2}
                    resolvents.add(frozenset(new_clause))
        return resolvents
    
    # def entails(
    #     self,
    #     kb: KnowledgeBaseCNF,
    #     alpha: Clause,
    #     max_steps: int = 100000
    #     ) -> Tuple[bool, List[str], Dict[str, int]]:
    #     """
    #     Checks KB |= (disjunction in 'alpha') via refutation:
    #     i.e., test unsat(KB ∧ ¬alpha). Here alpha is a single-literal clause
    #     or small disjunction that we want to prove.
    #     """

    #     clauses = set(kb.all_clauses())
    #     trace: List[str] = []

    #     # Negate α and add to clause set
    #     neg_alpha_units = [Literal(l.pred, l.x, l.y, not l.neg) for l in alpha]
    #     for lit in neg_alpha_units:
    #         unit = frozenset([lit])
    #         if unit not in clauses:
    #             clauses.add(unit)
    #             trace.append(f"[Assume ¬α] {clause_str(unit)}")

    #     new: Set[frozenset] = set()
    #     steps = 0
    #     stats = {"resolutions": 0, "unifications": 0}

    #     # --- HARD LIMITS to avoid infinite or combinatorial blow-up ---
    #     MAX_RESOLUTIONS = 20000
    #     MAX_CLAUSES = 5000

    #     while True:
    #         steps += 1
    #         if steps > max_steps or len(clauses) > MAX_CLAUSES or stats["resolutions"] > MAX_RESOLUTIONS:
    #             trace.append("[⚠] Resolution capped to prevent infinite search.")
    #             return False, trace, stats

    #         produced_empty = False
    #         cl_list = list(clauses)

    #         # Simple pair selection (can randomize or slice if large)
    #         for i in range(len(cl_list)):
    #             c1 = cl_list[i]
    #             for j in range(i + 1, len(cl_list)):
    #                 c2 = cl_list[j]
    #                 resolvents = self._resolve_pair(c1, c2)
    #                 stats["resolutions"] += 1

    #                 if frozenset() in resolvents:
    #                     trace.append(f"[Resolve] {clause_str(c1)} × {clause_str(c2)} ⇒ □")
    #                     produced_empty = True
    #                     break

    #                 for r in resolvents:
    #                     if len(r) == 0 or any(
    #                         l.neg != l2.neg and l.pred == l2.pred and l.x == l2.x and l.y == l2.y
    #                         for l in r for l2 in r
    #                     ):
    #                         continue  # tautology like A ∨ ¬A
    #                     if r not in clauses and r not in new:
    #                         new.add(r)
    #                         trace.append(f"[Resolve] {clause_str(c1)} × {clause_str(c2)} ⇒ {clause_str(r)}")

    #             if produced_empty:
    #                 break

    #         if produced_empty:
    #             return True, trace, stats

    #         if not new - clauses:  # no progress
    #             trace.append("[Resolution] No new clauses; not entailed.")
    #             return False, trace, stats

    #         clauses |= new
    #         new.clear()

    def entails(self, kb: KnowledgeBaseCNF, alpha: Clause, max_steps: int = 100000):
        clauses = set(kb.all_clauses())
        trace = []

        # Reset stats properly
        self.stats = {"resolutions": 0, "unifications": 0}

        # Negate α
        neg_alpha_units = [Literal(l.pred, l.x, l.y, not l.neg) for l in alpha]
        for lit in neg_alpha_units:
            unit = frozenset([lit])
            if unit not in clauses:
                clauses.add(unit)
                trace.append(f"[Assume ¬α] {clause_str(unit)}")

        new = set()
        steps = 0
        MAX_RESOLUTIONS = 20000
        MAX_CLAUSES = 5000

        while True:
            steps += 1
            if steps > max_steps or len(clauses) > MAX_CLAUSES or self.stats["resolutions"] > MAX_RESOLUTIONS:
                trace.append("[⚠] Resolution capped to prevent infinite search.")
                return False, trace, self.stats

            produced_empty = False
            cl_list = list(clauses)

            for i in range(len(cl_list)):
                for j in range(i + 1, len(cl_list)):
                    c1, c2 = cl_list[i], cl_list[j]
                    resolvents = self._resolve_pair(c1, c2)
                    self.stats["resolutions"] += 1

                    if frozenset() in resolvents:
                        trace.append(f"[Resolve] {clause_str(c1)} × {clause_str(c2)} ⇒ □")
                        produced_empty = True
                        break

                    for r in resolvents:
                        if any(l.pred == l2.pred and l.x == l2.x and l.y == l2.y and l.neg != l2.neg for l in r for l2 in r):
                            continue  # tautology
                        if r not in clauses and r not in new:
                            new.add(r)
                            trace.append(f"[Resolve] {clause_str(c1)} × {clause_str(c2)} ⇒ {clause_str(r)}")

                if produced_empty:
                    break

            if produced_empty:
                return True, trace, self.stats

            if not new - clauses:
                trace.append("[Resolution] No new clauses; not entailed.")
                return False, trace, self.stats

            clauses |= new
            new.clear()

# ---------------------------
# 6) Query evaluation
# ---------------------------
@dataclass
class SolverResult:
    result: str  # SAFE / UNSAFE / RISKY
    trace: List[str]
    stats: Dict[str,int]
    expected: Optional[str] = None

def evaluate_query(puzzle: PuzzleParser) -> SolverResult:
    kb = build_kb_from_puzzle(puzzle)
    resolver = Resolver()

    qx, qy = puzzle.query  # type: ignore

    # SAFE if KB |= ~Pit(q) AND KB |= ~Wumpus(q)
    # UNSAFE if KB |= Pit(q) OR KB |= Wumpus(q)
    # else RISKY
    alpha_not_pit = frozenset([Literal("Pit", qx, qy, True)])
    alpha_not_w = frozenset([Literal("Wumpus", qx, qy, True)])
    alpha_pit    = frozenset([Literal("Pit", qx, qy, False)])
    alpha_w      = frozenset([Literal("Wumpus", qx, qy, False)])

    t1, tr1, st1 = resolver.entails(kb, alpha_not_pit)
    # we continue using the same resolver to accumulate global counts
    t2, tr2, st2 = resolver.entails(kb, alpha_not_w)

    unsafe_pit, tr3, st3 = resolver.entails(kb, alpha_pit)
    unsafe_w,   tr4, st4 = resolver.entails(kb, alpha_w)

    # Merge traces & stats
    trace = []
    trace += kb.trace
    trace.append(f"[Query] Is ~Pit({qx},{qy}) entailed?")
    trace += tr1
    trace.append(f"[Query] Is ~Wumpus({qx},{qy}) entailed?")
    trace += tr2
    trace.append(f"[Query] Is Pit({qx},{qy}) entailed?")
    trace += tr3
    trace.append(f"[Query] Is Wumpus({qx},{qy}) entailed?")
    trace += tr4

    stats = resolver.stats  # already cumulative

    if t1 and t2:
        verdict = "SAFE"
    elif unsafe_pit or unsafe_w:
        verdict = "UNSAFE"
    else:
        verdict = "RISKY"

    trace.append(f"[Verdict] {verdict}")

    return SolverResult(
        result=verdict,
        trace=trace,
        stats=stats,
        expected=puzzle.expected_resolution or None
    )

class OutputWriter:
    def __init__(self, result: SolverResult):
        self.result = result

    def write_console(self, max_trace: int = 200):
        print("==== REASONING TRACE ====")
        for i, line in enumerate(self.result.trace):
            if i >= max_trace:
                print(f"... (trace truncated at {max_trace} lines) ...")
                break
            print(line)
        print("\n==== RESULT ====")
        print(f"Final Resolution: {self.result.result}")
        if self.result.expected:
            print(f"Expected (from file): {self.result.expected}")
        print("\n==== STATS ====")
        for k, v in self.result.stats.items():
            print(f"{k}: {v}")

# ---------------------------
# 8) Main
# ---------------------------
def main():
    if len(sys.argv) < 2:
        print("Usage: python wumpus_fol.py <puzzle_file.txt>")
        sys.exit(1)
    path = sys.argv[1]
    puzzle = PuzzleParser().parse_file(path)
    res = evaluate_query(puzzle)
    OutputWriter(res).write_console()


if __name__ == "__main__":
    main()

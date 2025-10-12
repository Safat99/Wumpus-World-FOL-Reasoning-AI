# wumpus/knowledge_base_fol_lite.py
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Set, Dict

from wumpus.logic import Const, Pred, Literal, Clause, Lit, normalize_clause

# ---- literal helpers
def Pit(x: Const, y: Const, neg: bool=False) -> Literal:    return Lit("Pit",    (x,y), neg)
def Wumpus(x: Const, y: Const, neg: bool=False) -> Literal: return Lit("Wumpus", (x,y), neg)
def Breeze(x: Const, y: Const, neg: bool=False) -> Literal: return Lit("Breeze", (x,y), neg)
def Stench(x: Const, y: Const, neg: bool=False) -> Literal: return Lit("Stench", (x,y), neg)

@dataclass
class KBConfig:
    grid_size: int
    arrows: int  # K

class KnowledgeBaseFOL:
    """
    Memory-lite CNF:
      - Unit facts: Breeze/¬Breeze, Stench/¬Stench at visited cells
      - Visited ⇒ ¬Pit & ¬Wumpus (unit facts)
      - Local sensor axioms (after pruning domains)
      - Exactly-K(Wumpus) ONLY over pruned candidate set C
    """
    def __init__(self, steps, cfg: KBConfig):
        self.steps = steps
        self.N = cfg.grid_size
        self.K = cfg.arrows

        self.clauses: List[Clause] = []
        self.visited: Set[Tuple[int,int]] = set()

        # constants cache
        self.C: Dict[Tuple[int,int], Tuple[Const,Const]] = {
            (x,y): (Const(str(x)), Const(str(y))) for x in range(self.N) for y in range(self.N)
        }

        # store percept sets for pruning
        self.S_pos: Set[Tuple[int,int]] = set()  # stench true
        self.S_neg: Set[Tuple[int,int]] = set()  # stench false
        self.B_pos: Set[Tuple[int,int]] = set()
        self.B_neg: Set[Tuple[int,int]] = set()

        self._ingest_percepts()
        self._encode_visited_is_safe()
        # PRUNE WUMPUS DOMAIN FIRST (key memory saver)
        self.CandW = self._wumpus_candidates_pruned()
        self._encode_local_sensor_axioms()      # built using pruned sets
        self._encode_exactly_K_wumpus()         # over CandW only

        # normalize all once
        self.clauses = [normalize_clause(c) for c in self.clauses]

    def get_clauses(self) -> List[Clause]:
        return self.clauses

    def neighbors(self, x: int, y: int) -> List[Tuple[int,int]]:
        N = self.N
        out = []
        if x > 0:   out.append((x-1, y))
        if x < N-1: out.append((x+1, y))
        if y > 0:   out.append((x, y-1))
        if y < N-1: out.append((x, y+1))
        return out

    def _ingest_percepts(self):
        for s in self.steps:
            self.visited.add((s.x, s.y))
            cx, cy = self.C[(s.x, s.y)]
            # unit percept facts
            self.clauses.append(Clause((Breeze(cx, cy, neg=not s.breeze),)))
            self.clauses.append(Clause((Stench(cx, cy, neg=not s.stench),)))
            # track sets
            (self.B_pos if s.breeze else self.B_neg).add((s.x, s.y))
            (self.S_pos if s.stench else self.S_neg).add((s.x, s.y))

    def _encode_visited_is_safe(self):
        for (x, y) in self.visited:
            cx, cy = self.C[(x, y)]
            self.clauses.append(Clause((Pit(cx, cy, neg=True),)))
            self.clauses.append(Clause((Wumpus(cx, cy, neg=True),)))

    def _wumpus_candidates_pruned(self) -> List[Tuple[int,int]]:
        """C = neighbors of S_pos MINUS neighbors of S_neg MINUS visited."""
        cand: Set[Tuple[int,int]] = set()
        banned: Set[Tuple[int,int]] = set()

        for (x,y) in self.S_pos:
            cand.update(self.neighbors(x,y))
        for (x,y) in self.S_neg:
            banned.update(self.neighbors(x,y))

        cand -= banned
        cand -= self.visited
        return sorted(cand)

    def _encode_local_sensor_axioms(self):
        """
        Use pruned semantics for Wumpus side:
            Stench(v) → OR W(neighbors(v) ∩ CandW)
            ¬Stench(v) → ∀n∈neighbors(v): ¬W(n)   (still include; most get pruned by visited/banned anyway)
        Pit side is unchanged (no global count), but we still encode both directions for strong propagation.
        """
        for s in self.steps:
            x, y = s.x, s.y
            cx, cy = self.C[(x, y)]
            nbs = self.neighbors(x, y)

            # --- Breeze rules ---
            pit_nbs = [Pit(*self.C[n]) for n in nbs]
            if pit_nbs:
                self.clauses.append(Clause((Breeze(cx, cy, neg=True),) + tuple(pit_nbs)))
            for nx, ny in nbs:
                cnx, cny = self.C[(nx, ny)]
                self.clauses.append(Clause((Breeze(cx, cy), Pit(cnx, cny, neg=True))))

            # --- Stench rules (with prune) ---
            w_nbs = [Wumpus(*self.C[n]) for n in nbs if n in self.CandW]
            if w_nbs:
                self.clauses.append(Clause((Stench(cx, cy, neg=True),) + tuple(w_nbs)))
            else:
                # If no candidate neighbor survives, Stench(v) would make KB inconsistent.
                # We still add ¬Stench(v) ∨ (big OR) as ¬Stench(v) since OR is empty.
                self.clauses.append(Clause((Stench(cx, cy, neg=True),)))

            for nx, ny in nbs:
                cnx, cny = self.C[(nx, ny)]
                self.clauses.append(Clause((Stench(cx, cy), Wumpus(cnx, cny, neg=True))))

    # -------- Exactly-K(Wumpus) over CandW (sequential counter) --------
    def _encode_exactly_K_wumpus(self):
        cells = self.CandW
        n = len(cells)
        K = self.K
        if n == 0:
            return
        # AtMostK
        if K < n:
            self._sc_at_most_k(cells, K)
        # AtLeastK via AtMost(n-K) on negations
        L = n - K
        if 0 < L < n:
            self._sc_at_most_k_neg(cells, L)

    def _sc_at_most_k(self, cells: List[Tuple[int,int]], K: int):
        """Sinz sequential counter on positive W(x,y) for ≤K."""
        n = len(cells)
        def Xi(i: int) -> Literal:
            x,y = cells[i-1]; cx,cy = self.C[(x,y)]
            return Wumpus(cx, cy)
        def S(i: int, j: int) -> Literal:
            return Literal(Pred("SC", (Const(str(i)), Const(str(j)))), neg=False)

        # (¬X_i ∨ S(i,1))
        for i in range(1, n+1):
            self.clauses.append(Clause((Xi(i).complement(), S(i,1))))
        # (¬S(i-1,j) ∨ S(i,j))
        for i in range(2, n+1):
            for j in range(1, K+1):
                self.clauses.append(Clause((Literal(Pred("SC", (Const(str(i-1)), Const(str(j)))), True), S(i,j))))
        # (¬X_i ∨ ¬S(i-1,j-1) ∨ S(i,j))
        for i in range(2, n+1):
            for j in range(2, K+1):
                self.clauses.append(Clause((Xi(i).complement(),
                                            Literal(Pred("SC", (Const(str(i-1)), Const(str(j-1)))), True),
                                            S(i,j))))

    def _sc_at_most_k_neg(self, cells: List[Tuple[int,int]], L: int):
        """Sequential counter on negated variables for ≤L on ¬W → enforces ≥K on W."""
        n = len(cells)
        def nXi(i: int) -> Literal:
            x,y = cells[i-1]; cx,cy = self.C[(x,y)]
            return Wumpus(cx, cy, neg=True)
        def S2(i: int, j: int) -> Literal:
            return Literal(Pred("SCN", (Const(str(i)), Const(str(j)))), neg=False)

        # (¬¬X_i ∨ S2(i,1)) == (X_i ∨ S2(i,1))
        for i in range(1, n+1):
            self.clauses.append(Clause((nXi(i).complement(), S2(i,1))))
        # (¬S2(i-1,j) ∨ S2(i,j))
        for i in range(2, n+1):
            for j in range(1, L+1):
                self.clauses.append(Clause((Literal(Pred("SCN", (Const(str(i-1)), Const(str(j)))), True), S2(i,j))))
        # (¬¬X_i ∨ ¬S2(i-1,j-1) ∨ S2(i,j)) == (X_i ∨ ¬S2(...) ∨ S2(...))
        for i in range(2, n+1):
            for j in range(2, L+1):
                self.clauses.append(Clause((nXi(i).complement(),
                                            Literal(Pred("SCN", (Const(str(i-1)), Const(str(j-1)))), True),
                                            S2(i,j))))

# wumpus/inference_engine_resolve_lite.py
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Dict, Set, DefaultDict
from collections import defaultdict, deque

from wumpus.logic import Const, Pred, Literal, Clause, normalize_clause

# helpers
def Pit(x: Const, y: Const, neg: bool=False) -> Literal:    return Literal(Pred("Pit",    (x,y)), neg)
def Wumpus(x: Const, y: Const, neg: bool=False) -> Literal: return Literal(Pred("Wumpus", (x,y)), neg)

@dataclass
class EntailmentResult:
    entailed: bool
    resolutions: int
    unifications: int
    derived: int

class InferenceEngineFOL:
    """
    Ground resolution with:
      - set-of-support (start from ¬query),
      - unit propagation (queue),
      - predicate indexing to only resolve complementary predicates,
      - counts 'unifications' as ground literal matches.
    """
    def __init__(self, kb_clauses: List[Clause], grid_size: int, query_xy: Tuple[int,int]):
        self.base = [normalize_clause(c) for c in kb_clauses]
        self.N = grid_size
        self.qx, self.qy = query_xy
        self.trace: List[str] = []

    def _const(self, x: int, y: int) -> Tuple[Const, Const]:
        return (Const(str(x)), Const(str(y)))

    def _negate(self, L: Literal) -> List[Clause]:
        return [Clause((L.complement(),))]

    # index by predicate name and sign for quick partner lookup
    def _index_clauses(self, clauses: Set[Clause]) -> Dict[Tuple[str,bool], List[Tuple[Clause,int]]]:
        idx: DefaultDict[Tuple[str,bool], List[Tuple[Clause,int]]] = defaultdict(list)
        for c in clauses:
            for i, L in enumerate(c.lits):
                idx[(L.pred.name, L.neg)].append((c, i))
        return idx

    def _resolve_on(self, C1: Clause, i: int, partners: List[Tuple[Clause,int]], stats: Dict[str,int]) -> List[Clause]:
        """Resolve C1 on literal index i with any partner having complementary literal."""
        out: List[Clause] = []
        L1 = C1.lits[i]
        for (C2, j) in partners:
            L2 = C2.lits[j]
            # ground complementary test
            if L1.neg == L2.neg: 
                continue
            if L1.pred.name != L2.pred.name or L1.pred.args != L2.pred.args:
                continue
            # 'unification' = ground match
            stats["unifications"] += 1
            # resolvent = (C1\i) ∪ (C2\j)
            new_lits = C1.lits[:i] + C1.lits[i+1:] + C2.lits[:j] + C2.lits[j+1:]
            R = normalize_clause(Clause(new_lits))
            if R.is_empty():
                stats["resolutions"] += 1
                out.append(R)
            else:
                # simple tautology check
                lits = set((L.neg, L.pred.name, tuple(L.pred.args)) for L in R.lits)
                taut = any((not neg, name, args) in lits and (neg, name, args) in lits
                           for (neg, name, args) in list(lits))
                if not taut:
                    stats["resolutions"] += 1
                    out.append(R)
        return out

    def _refute(self, neg_query: List[Clause]) -> EntailmentResult:
        # working sets
        usable: Set[Clause] = set(self.base)
        sos: Set[Clause] = set(neg_query)

        stats: Dict[str,int] = {"resolutions": 0, "unifications": 0}

        # unit propagation queue from SOS
        unit_q: deque[Clause] = deque([c for c in sos if len(c.lits) == 1])

        # clause caches to avoid duplicates
        seen: Set[Clause] = set(usable) | set(sos)

        # build predicate index for usable
        idx = self._index_clauses(usable)

        while True:
            # 1) If there is a unit in SOS, resolve it first (unit preference)
            while unit_q:
                U = unit_q.popleft()
                if U not in sos:  # may have been resolved away
                    continue
                L = U.lits[0]
                partners = idx.get((L.pred.name, not L.neg), [])
                resolvents = self._resolve_on(U, 0, partners, stats)
                for R in resolvents:
                    if R.is_empty():
                        self.trace.append(f"[RESOLVE] {U} with partner -> □")
                        return EntailmentResult(True, stats["resolutions"], stats["unifications"], len(seen))
                    if R not in seen:
                        seen.add(R)
                        sos.add(R)
                        # update index for newly derived clause on usable side too
                        for i, LR in enumerate(R.lits):
                            idx[(LR.pred.name, LR.neg)].append((R, i))
                        if len(R.lits) == 1:
                            unit_q.append(R)

            # 2) No units? pick a non-unit from SOS and resolve with usable
            progressed = False
            idx = self._index_clauses(usable)  # refresh usable index
            for C in list(sos):
                for i, L in enumerate(C.lits):
                    partners = idx.get((L.pred.name, not L.neg), [])
                    if not partners:
                        continue
                    resolvents = self._resolve_on(C, i, partners, stats)
                    for R in resolvents:
                        if R.is_empty():
                            self.trace.append(f"[RESOLVE] {C} with partner -> □")
                            return EntailmentResult(True, stats["resolutions"], stats["unifications"], len(seen))
                        if R not in seen:
                            seen.add(R)
                            sos.add(R)
                            progressed = True
                            if len(R.lits) == 1:
                                unit_q.append(R)
            if not progressed:
                return EntailmentResult(False, stats["resolutions"], stats["unifications"], len(seen))

    def solve_query(self) -> Tuple[str, List[str]]:
        cx, cy = self._const(self.qx, self.qy)
        self.trace.append("=== START RESOLUTION (lite, ground, indexed) ===")
        self.trace.append(f"Query: ({self.qx},{self.qy})")

        pit_yes = self._refute([Clause((Pit(cx, cy).complement(),))])   # prove Pit(q)
        self.trace.append(f"[CHECK] Pit => entailed={pit_yes.entailed} res={pit_yes.resolutions} uni={pit_yes.unifications}")

        pit_no  = self._refute([Clause((Pit(cx, cy),))])                # prove ¬Pit(q)
        self.trace.append(f"[CHECK] ¬Pit => entailed={pit_no.entailed} res={pit_no.resolutions} uni={pit_no.unifications}")

        w_yes   = self._refute([Clause((Wumpus(cx, cy).complement(),))]) # prove W(q)
        self.trace.append(f"[CHECK] Wumpus => entailed={w_yes.entailed} res={w_yes.resolutions} uni={w_yes.unifications}")

        w_no    = self._refute([Clause((Wumpus(cx, cy),))])             # prove ¬W(q)
        self.trace.append(f"[CHECK] ¬Wumpus => entailed={w_no.entailed} res={w_no.resolutions} uni={w_no.unifications}")

        total_res = pit_yes.resolutions + pit_no.resolutions + w_yes.resolutions + w_no.resolutions
        total_uni = pit_yes.unifications + pit_no.unifications + w_yes.unifications + w_no.unifications
        self.trace.append(f"[STATS] total resolutions={total_res} total unifications={total_uni}")

        if pit_yes.entailed or w_yes.entailed:
            result = "UNSAFE"
        elif pit_no.entailed and w_no.entailed:
            result = "SAFE"
        else:
            result = "RISKY"

        self.trace.append(f"⇒ Final: {result}")
        return result, self.trace

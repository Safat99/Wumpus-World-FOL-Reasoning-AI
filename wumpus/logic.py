# wumpus/logic.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, List, Dict

@dataclass(frozen=True)
class Const:
    name: str
    def __str__(self): return self.name

@dataclass(frozen=True)
class Pred:
    name: str
    args: Tuple[Const, ...]
    def __str__(self): return f"{self.name}(" + ",".join(map(str, self.args)) + ")"

@dataclass(frozen=True)
class Literal:
    pred: Pred
    neg: bool = False
    def complement(self) -> "Literal": return Literal(self.pred, not self.neg)
    def __str__(self): return ("¬" if self.neg else "") + str(self.pred)

@dataclass(frozen=True)
class Clause:
    lits: Tuple[Literal, ...]  # disjunction
    def is_empty(self) -> bool: return len(self.lits) == 0
    def __str__(self): return "□" if not self.lits else " ∨ ".join(map(str, self.lits))

def Lit(name: str, args: Tuple[Const, ...], neg: bool=False) -> Literal:
    return Literal(Pred(name, args), neg)

def normalize_clause(c: Clause) -> Clause:
    seen = {}
    for L in c.lits:
        key = (L.neg, L.pred.name, tuple(L.pred.args))
        seen[key] = L
    lits = tuple(sorted(seen.values(), key=lambda L: (L.neg, L.pred.name, tuple(a.name for a in L.pred.args))))
    return Clause(lits)

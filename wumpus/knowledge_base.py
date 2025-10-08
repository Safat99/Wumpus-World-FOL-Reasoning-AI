from dataclasses import dataclass

@dataclass(frozen=True)
class Cell:
    x: int
    y: int

class KnowledgeBase:
    def __init__(self, steps, grid_size: int, arrows: int):
        self.steps = steps
        self.steps = steps
        self.grid_size = grid_size
        self.arrows = arrows
        self.rules = []
        self._load_rules()
        # self.rules = self._load_wumpus_rules()

    def _load_wumpus_rules(self):
        """All logical rules of Wumpus World."""
        return {
            "R1": "Adjacency(x,y) ↔ |x-x'|+|y-y'|= 1 ∧ WithinGrid(x',y')",
            "R2": "Visited(x,y) → ¬Pit(x,y) ∧ ¬Wumpus(x,y)",
            "R3": "Breeze(x,y) → ∃ Adj(x,y) with Pit",
            "R4": "¬Breeze(x,y) → all Adj(x,y) have ¬Pit",
            "R5": "Stench(x,y) → ∃ Adj(x,y) with Wumpus",
            "R6": "¬Stench(x,y) → all Adj(x,y) have ¬Wumpus",
            "R7": "Pit(x,y) ∨ Wumpus(x,y) → Unsafe(x,y)",
            "R8": "¬Pit(x,y) ∧ ¬Wumpus(x,y) → Safe(x,y)",
            "R9": "¬Safe(x,y) ∧ ¬Unsafe(x,y) → Risky(x,y)"
        }

    def get_rules(self):
        return self.rules

    def get_facts(self) -> dict:
        visited = []
        breeze = []
        nobreeze = []
        stench = []
        nostench = []
        
        for s in self.steps:
            visited.append((s.x, s.y))
            if s.breeze:
                breeze.append((s.x, s.y))
            else:
                nobreeze.append((s.x, s.y))
            if s.stench:
                stench.append((s.x, s.y))
            else:
                nostench.append((s.x, s.y))
                
        return {
            "grid_size": self.grid_size,
            "arrows": self.arrows,           # == number of Wumpuses (K)
            "visited": visited,
            "breeze": breeze,
            "nobreeze": nobreeze,
            "stench": stench,
            "nostench": nostench
        }
        
    # ----- rule docs (for tracing / prints) -----
    def _load_rules(self):
        # Adjacency
        self.rules.append("R1: Adjacent((x,y),(x±1,y)) or ((x,y),(x,y±1)) within bounds.")

        # Pit rules
        self.rules.append("R2: Breeze(x,y)  ->  ∃n∈Adj(x,y): Pit(n)")
        self.rules.append("R3: ¬Breeze(x,y) ->  ∀n∈Adj(x,y): ¬Pit(n)")

        # Wumpus rules (no uniqueness here; K given by ARROWS)
        self.rules.append("R4: Stench(x,y)  ->  ∃n∈Adj(x,y): Wumpus(n)")
        self.rules.append("R5: ¬Stench(x,y) ->  ∀n∈Adj(x,y): ¬Wumpus(n)")

        # Global K-Wumpus constraint from spec
        self.rules.append("R6: There are exactly K = ARROWS Wumpuses total.")
        self.rules.append("R7: Valid Wumpus placements must 'hit' every stench-neighbor set.")
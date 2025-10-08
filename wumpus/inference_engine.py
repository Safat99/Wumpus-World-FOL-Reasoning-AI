from itertools import combinations

class InferenceEngine:
    """
    Combines local deterministic inferences (from no-breeze/no-stench) with the
    global K-Wumpus hitting-set reasoning to classify the query cell.
    """
    def __init__(self, kb, grid_size, query):
        self.kb = kb
        self.grid_size = grid_size
        self.query = query
        self.trace = []

    # ---------- helpers ----------
    def neighbors(self, x, y):
        n = self.grid_size
        res = []
        if x > 0:         res.append((x - 1, y))
        if x < n - 1:     res.append((x + 1, y))
        if y > 0:         res.append((x, y - 1))
        if y < n - 1:     res.append((x, y + 1))
        return res

    def _log(self, msg):
        self.trace.append(msg)
    
    
    # ---------- PIT reasoning (local) ----------
    def _infer_pits(self, facts):
        pit_no = set()   # proven no-pit
        pit_yes = set()  # proven pit (rare but possible)
        
        # visited cells are safe → no pit
        for v in facts["visited"]:
            pit_no.add(v)


        # R3: no-breeze => all neighbors are no-pit (¬Breeze ⇒ all neighbors ¬Pit)
        for (x, y) in facts["nobreeze"]:
            for nb in self.neighbors(x, y):
                if nb not in pit_no:
                    pit_no.add(nb)
            self._log(f"[PIT] ¬Breeze at {(x,y)} ⇒ neighbors {self.neighbors(x,y)} are ¬Pit")

        # R2 + elimination: if Breeze at v and all but one neighbor are ¬Pit -> remaining must be Pit
        for (x, y) in facts["breeze"]:
            nbs = self.neighbors(x, y)
            unknown = [c for c in nbs if c not in pit_no]
            if len(unknown) == 0:
                # A Breeze with no possible pit neighbor would be inconsistent; ignore for assignment boards.
                self._log(f"[PIT] Breeze at {(x,y)} but no remaining candidates (inconsistent).")
            elif len(unknown) == 1:
                q = unknown[0]
                pit_yes.add(q)
                self._log(f"[PIT] Breeze at {(x,y)} with all other neighbors ¬Pit ⇒ Pit forced at {q}")

        return pit_no, pit_yes
    
    # ---------- WUMPUS reasoning (global K) ----------
    def _build_wumpus_sets(self, facts):
        # Candidate sets per stench cell, after pruning neighbors of any ¬Stench
        neighbor_set = []          # list of sets (each stench cell's viable neighbor set)
        banned = set()
        visited = set(facts["visited"])
        
        # neighbors of any ¬Stench cell cannot be W
        for (x, y) in facts["nostench"]:
            banned.update(self.neighbors(x, y))
        if banned:
            self._log(f"[W] From ¬Stench cells, banned neighbors: {sorted(banned)}")

        for (x, y) in facts["stench"]:
            cand = set(self.neighbors(x, y))
            # remove neighbors banned by ¬Stench AND remove visited cells (visited are safe)
            cand -= banned
            cand -= visited
            neighbor_set.append(cand)
            self._log(f"[W] Stench at {(x,y)} ⇒ needs W in one of {sorted(cand)}")

        # global candidate pool
        pool = set().union(*neighbor_set) if neighbor_set else set()
        
        # also ensure pool never contains visited cells (defensive)
        pool -= visited
        
        return neighbor_set, pool
    
    def _exists_hitting_set(self, neighbor_set, pool, K, include=set(), exclude=set()):
        """
        Backtracking existence check for a size-K hitting set of 'pool' that hits every set in neighbor_set,
        with some cells forced included/excluded. Efficient enough because K <= 9 and pool is small.
        """
        # apply include/exclude
        pool = set(pool) - set(exclude)
        chosen = set(include)

        # Remove sets already hit by 'chosen'; shrink sets by removing excluded/past-chosen
        remaining = []
        for s in neighbor_set:
            if s & chosen:
                continue  # already hit
            r = set(s) & pool  # remove excluded
            if not r:
                return False   # cannot hit this set
            remaining.append(r)

        K_left = K - len(chosen)
        if K_left < 0:
            return False
        if not remaining:
            return True        # all constraints satisfied with current 'chosen'

        # Simple bound: must be able to pick at most K_left elements
        if len(pool) < K_left:
            return False

        # Heuristic: pick the smallest remaining set first (branching factor reduction)
        remaining.sort(key=len)
        target = remaining[0]

        # Try each candidate from the smallest set
        for c in sorted(target):
            if c not in pool: 
                continue
            # choose c
            new_include = chosen | {c}
            if self._exists_hitting_set(remaining, pool - {c}, K, include=new_include, exclude=exclude):
                return True

        return False
    
    def _wumpus_status(self, facts, q):
        neighbor_set, pool = self._build_wumpus_sets(facts)
        K = facts["arrows"]
        if not neighbor_set:
            # No stench anywhere -> no Wumpus adjacent to any visited cell; with K>0 that's okay (they can be far).
            # For the query, unless a ¬Stench bans it directly, we cannot force anything globally.
            self._log("[W] No stench constraints; Wumpus location unconstrained by visited area.")
            return False, False  # (forbid, must) both False => unknown

        # Quick direct ban: if q was banned by any ¬Stench neighbor step, it won't be in pool.
        w_forbid = q not in pool

        # Check if there exists a valid K-set including q
        incl_exists = self._exists_hitting_set(neighbor_set, pool, K, include={q}) if q in pool else False
        # Check if there exists a valid K-set excluding q
        excl_exists = self._exists_hitting_set(neighbor_set, pool, K, exclude={q})

        # Interpret:
        # - If no valid set includes q -> q is forbidden for Wumpus
        # - If every valid set must include q -> q is 'must'
        if not incl_exists:
            w_forbid = True
        w_must = incl_exists and not excl_exists

        if w_forbid:
            self._log(f"[W] No valid size-{K} Wumpus placement includes {q} ⇒ ¬W({q})")
        elif w_must:
            self._log(f"[W] Every valid size-{K} placement includes {q} ⇒ W({q})")
        else:
            self._log(f"[W] There exist valid size-{K} placements both with and without {q} ⇒ W({q}) unknown")

        return w_forbid, w_must
    
    
    
    # ---------- main ----------
    def solve_query(self):
        facts = self.kb.get_facts()
        q = self.query

        self._log("=== START INFERENCE ===")
        self._log(f"Grid: {facts['grid_size']}x{facts['grid_size']} | K (Wumpuses) = {facts['arrows']} | Query: {q}")
        self._log(f"Visited: {len(facts['visited'])} cells")
        self._log(f"Breeze T: {len(facts['breeze'])}, F: {len(facts['nobreeze'])}; "
                  f"Stench T: {len(facts['stench'])}, F: {len(facts['nostench'])}")

        # PITS
        pit_no, pit_yes = self._infer_pits(facts)
        pit_status = "unknown"
        if q in pit_yes:
            pit_status = "pit"
        elif q in pit_no:
            pit_status = "no_pit"
        self._log(f"[PIT] Status at {q}: {pit_status}")

        # WUMPUS
        w_forbid, w_must = self._wumpus_status(facts, q)
        w_status = "must" if w_must else ("forbid" if w_forbid else "unknown")
        self._log(f"[W] Status at {q}: {w_status}")

        # COMBINE
        if pit_status == "pit" or w_must:
            result = "UNSAFE"
        elif (pit_status == "no_pit") and w_forbid:
            result = "SAFE"
        else:
            result = "RISKY"

        self._log(f"⇒ Final: {result}")
        return result, self.trace
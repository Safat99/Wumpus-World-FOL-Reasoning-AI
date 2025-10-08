from dataclasses import dataclass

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
        """Reads the input file and populates attributes."""
        with open(filepath, "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                if line.startswith("GRID:"):
                    self.grid_size = int(line.split(":")[1].split("x")[0])
                elif line.startswith("ARROWS:"):
                    self.num_of_arrows = int(line.split(":")[1])
                elif line.startswith("("):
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
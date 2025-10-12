"""
run_all.py
-----------
Batch runner for all Wumpus puzzles (for personal analysis).
Runs every .txt puzzle file in wumpus_paths_/
Generates result .txt files in the same folders
and a single CSV summary file for analysis.
"""

import os
import csv
from main import PuzzleParser, evaluate_query

# === BASE SETTINGS ===
BASE_DIR = "_wumpus_paths_"
SUMMARY_FILE = "summary_results.csv"

# === Collect all puzzle files ===
puzzle_files = []
for difficulty in ["easy", "medium", "hard"]:
    folder = os.path.join(BASE_DIR, difficulty)
    for file in os.listdir(folder):
        if file.startswith("path_") and file.endswith(".txt"):
            puzzle_files.append(os.path.join(folder, file))

print(f"Found {len(puzzle_files)} puzzles to evaluate.\n")

# === Prepare CSV summary file ===
with open(SUMMARY_FILE, "w", newline="") as csvfile:
    writer = csv.writer(csvfile)
    writer.writerow([
        "Difficulty",
        "PathFile",
        "Expected",
        "Result",
        "Resolutions",
        "Unifications",
        "TraceLength",
    ])

    # === Process each puzzle ===
    for path_file in puzzle_files:
        try:
            # Parse puzzle file
            puzzle = PuzzleParser().parse_file(path_file)

            # Evaluate the query
            result = evaluate_query(puzzle)

            # Determine file info
            difficulty = os.path.basename(os.path.dirname(path_file))
            path_name = os.path.basename(path_file)

            # === Save output in the same folder ===
            output_file = os.path.join(
                os.path.dirname(path_file),
                f"{os.path.splitext(path_name)[0]}_output.txt"
            )

            with open(output_file, "w") as f:
                f.write("==== REASONING TRACE ====\n")
                for line in result.trace:
                    f.write(line + "\n")

                f.write("\n==== RESULT ====\n")
                f.write(f"Final Resolution: {result.result}\n")
                if result.expected:
                    f.write(f"Expected (from file): {result.expected}\n")

                f.write("\n==== STATS ====\n")
                for k, v in result.stats.items():
                    f.write(f"{k}: {v}\n")

                f.write(f"\nQUERY: {result.result}\n")

            # === Compute metrics ===
            resolutions = result.stats.get("resolutions", 0)
            unifications = result.stats.get("unifications", 0)
            trace_len = len(result.trace)

            # Write one row to summary
            writer.writerow([
                difficulty,
                path_name,
                result.expected or "N/A",
                result.result,
                resolutions,
                unifications,
                trace_len,
            ])

            print(f"{path_name}: {result.result} (Expected: {result.expected})")

        except Exception as e:
            print(f" Error processing {path_file}: {e}")

print(f"\n Summary written to {SUMMARY_FILE}")
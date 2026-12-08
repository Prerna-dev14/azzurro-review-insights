"""Import a CSV export received with permission into the local dashboard."""
import csv
import sys
from pathlib import Path
from app import add_rows, seed_demo

def main():
    if len(sys.argv) != 2:
        print("Usage: python import_csv.py path/to/reviews.csv")
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"File not found: {path}")
        return 2
    seed_demo()
    with path.open(encoding="utf-8-sig", newline="") as f:
        result = add_rows(csv.DictReader(f))
    print(f"Imported {result['added']} row(s); skipped {result['skipped']}.")
    for issue in result["errors"]:
        print(f"Row {issue['row']}: {issue['error']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

"""Run the SQLite report against the three archived AWS trials, offline."""
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def report(directory=ROOT / "docs"):
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE jobs (
            mode TEXT, sequence INTEGER, worker INTEGER, submitted_s REAL,
            wait_s REAL, total_s REAL, verified INTEGER,
            PRIMARY KEY (mode, sequence))""")
        for mode in ("one", "adaptive", "two"):
            with (directory / f"aws-{mode}.csv").open(newline="") as source:
                db.executemany("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?)", (
                    (mode, int(r["sequence"]), int(r["worker"]), float(r["submitted_s"]),
                     float(r["wait_s"]), float(r["total_s"]), r["verified"] == "True")
                    for r in csv.DictReader(source)
                ))
        query = (ROOT / "cloud/performance.sql").read_text()
        return [dict(row) for row in db.execute(query)]


if __name__ == "__main__":
    rows = report()
    print(" | ".join(rows[0]))
    for row in rows:
        print(" | ".join("n/a" if v is None else str(v) for v in row.values()))

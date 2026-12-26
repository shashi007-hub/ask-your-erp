"""Prints the table dump files of one LiveSQLBench-large database in load order, or its FK statements.

Load order is the official init script's table list (data only, never executed here), then any
remaining per-table file. The *_full.sql files are skipped: some are incomplete.
  python3 -I eval/livesqlbench/table_order.py files <dumps_dir> <db_id>
  python3 -I eval/livesqlbench/table_order.py fks <dumps_dir> <db_id>
"""

import re
import sys
from pathlib import Path

FK = re.compile(r"ALTER TABLE ONLY [^;]*?ADD CONSTRAINT [^;]*?FOREIGN KEY [^;]*;", re.S)


def ordered_files(dumps: Path, db_id: str) -> list[Path]:
    folder = dumps / f"{db_id}_template"
    script = (dumps / "init-databases_postgresql_large.sh").read_text(encoding="utf-8")
    found = re.search(rf'\["{db_id}_template"\]="([^"]*)"', script)
    names = found.group(1).split() if found else []
    on_disk = {p.stem.lower(): p for p in folder.glob("*.sql") if not p.stem.endswith("_full")}
    # Match names case-insensitively: the list says "Facilities", the file is facilities.sql, and
    # on macOS both spellings open the same file (loading it twice duplicates rows).
    files = list(dict.fromkeys(on_disk[n.lower()] for n in names if n.lower() in on_disk))
    return files + sorted(p for p in on_disk.values() if p not in files)


def main() -> None:
    mode, dumps, db_id = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    files = ordered_files(dumps, db_id)
    if mode == "files":
        print("\n".join(str(p) for p in files))
        return
    for path in files:
        for stmt in FK.findall(path.read_text(encoding="utf-8")):
            print(stmt)


if __name__ == "__main__":
    main()

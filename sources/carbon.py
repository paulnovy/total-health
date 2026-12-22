"""Parse a fictional outside-call table inside the genome sandbox only."""
from pathlib import Path
import sys


def read():
    sys.path.insert(0, "/vault/genome/apps/api")
    from app.core.mtdna_pgx import PGX_SCHEMA, parse_pharmcat_calls_tsv

    table = Path("/vault/genome/mark-demo.tsv")
    calls = parse_pharmcat_calls_tsv(table, cyp2d6_caller="synthetic-cyp2d6-caller")
    return {"schema": PGX_SCHEMA, "synthetic": True, "sample_id": table.stem, "genes": calls}

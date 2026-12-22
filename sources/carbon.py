"""Parse a fictional outside-call table, never a production PGx result."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "apps/api"))
from app.core.mtdna_pgx import PGX_SCHEMA, parse_pharmcat_calls_tsv

table = Path(__file__).with_name("mark-demo.tsv")
calls = parse_pharmcat_calls_tsv(table, cyp2d6_caller="synthetic-cyp2d6-caller")
print(json.dumps({
    "schema": PGX_SCHEMA,
    "synthetic": True,
    "sample_id": table.stem,
    "genes": calls,
    "provenance": {"input": table.name, "parser": "parse_pharmcat_calls_tsv"},
}))

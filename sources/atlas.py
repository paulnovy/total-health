"""Project reference-only Reactome membership; no patient queries or genotypes."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "apps/api"))
from app.core.health_atlas import get_reference_atlas
from app.core.health_atlas_reactions import get_reference_reactions

catalog = {p["id"]: p["name_en"] for p in get_reference_atlas()["pathways"]}
context = {}
for gene, pathway in [("CYP2D6", "R-HSA-211981"), ("CYP3A4", "R-HSA-211981"),
                      ("UGT2B7", "R-HSA-156588")]:
    result = get_reference_reactions(pathway_id=pathway, gene_symbol=gene, limit=1)
    if not result or not result["total"] or result["source"]["release"] != 97:
        raise ValueError(f"Missing Reactome 97 context for {gene}")
    context[gene] = {"id": pathway, "name": catalog[pathway], "count": result["total"]}
print(json.dumps(context))

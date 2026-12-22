"""Small, auditable evidence rules for one synthetic codeine purchase."""
from datetime import date
import json
from pathlib import Path
import sys

LABEL = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=62a8b12a-e078-daa1-e063-6294a90a3a28"
CPIC = "https://pmc.ncbi.nlm.nih.gov/articles/PMC3289963/"
ROOT = Path(__file__).resolve().parent


def reported_course(day):
    # A planned end is not a verified stop or a prediction of enzyme recovery.
    today = date.fromisoformat(day["today"])
    return any(m["ingredient"] == "clarithromycin" and m["as_of"] == day["today"]
               and date.fromisoformat(m["start"]) <= today <= date.fromisoformat(m["end"])
               for m in day.get("medications", []))


def reported_variant(record, subject):
    return (record.get("sample_id") == subject == "mark-demo" and
            record.get("gene") == "UGT2B7" and record.get("variant") == "rs7439366"
            and record.get("reported") is True)


def assemble(pgx, antibiotic, variant, atlas, mode):
    if pgx["status"] not in ("alert", "unresolved"):
        raise ValueError("This diagram applies only to codeine")
    rapid = pgx["status"] == "alert"
    message = pgx["message"]
    if antibiotic:
        message += (" Your record also lists current clarithromycin use. It can inhibit CYP3A4 "
                    "and may increase morphine exposure from codeine. Mention both medicines "
                    "when you call.")
    signals = [
        {"gene": "CYP2D6", "level": "alert" if rapid else "unknown",
         "label": "Ultrarapid metabolizer" if rapid else "Phenotype unresolved",
         "detail": pgx["message"], "source": pgx["source"]},
        {"gene": "CYP3A4", "level": "alert" if antibiotic else "unknown",
         "label": "Clarithromycin reported" if antibiotic else "Overlap not established",
         "detail": ("Clarithromycin inhibits a route to norcodeine. More codeine may be "
                    "available for conversion to morphine. This is a potential interaction, "
                    "not a measurement of clearance." if antibiotic else
                    "No current overlap confirmed. This does not rule out residual inhibition "
                    "or other interacting medicines."), "source": LABEL},
        {"gene": "UGT2B7", "level": "context" if variant else "unknown",
         "label": "rs7439366 reported" if variant else "Variant not established",
         "detail": ("Evidence for an effect on codeine glucuronidation is conflicting. "
                    "No direction or extra risk is assigned." if variant else
                    "No matching variant observation. No effect inferred."), "source": CPIC},
    ]
    for signal in signals:
        signal["pathway"] = atlas[signal["gene"]]
    return {"case_id": "mark-demo", "mode": mode, "signals": signals, "message": message}


def render(case):
    template = (ROOT / "map.template.html").read_text()
    if template.count("__EVIDENCE__") != 1:
        raise ValueError("Missing or repeated evidence placeholder")
    data = json.dumps(case).replace("<", r"\u003c")
    output = ROOT / ".local/mark.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(template.replace("__EVIDENCE__", data))
    print("Local pathway view: .local/mark.html")


if __name__ == "__main__":
    # Each worker reads its own compartment. No list of drugs or variants crosses roles.
    if sys.argv[1:] == ["course"]:
        print(json.dumps(reported_course(json.loads(Path("/vault/life/day.json").read_text()))))
    elif sys.argv[1:] == ["variant", "mark-demo"]:
        print(json.dumps(reported_variant(json.loads(Path("/vault/genome/variant.json").read_text()),
                                          sys.argv[2])))
    else:
        raise SystemExit("Unsupported evidence request")

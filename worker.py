"""Executed by OpenShell. Read one compartment; return a bounded finding."""
import json
from pathlib import Path
import sys

from case_map import reported_course, reported_variant
from intake import day_summary, parse_receipt
from pgx import classify


def care(root, linked):
    if linked:
        import health
        record = health.read()
        day = json.loads((root / "scenario.json").read_text())
        day["care_plan"].update(last_checkup=record["last_checkup"], markers=record["markers"])
        day["watch"].update(heart_bpm=record["heart_bpm"], heart_at=record["heart_at"])
        day["medications"] = record["medications"]
    else:
        day = json.loads((root / "day.json").read_text())
    # Keep even the yes/no interaction finding local until the receipt is referred.
    Path("/sandbox/course.json").write_text(json.dumps(reported_course(day)))
    return day_summary(day)


def genetics(root, linked, subject, ingredient, *, withhold):
    if ingredient != "codeine" or subject != "mark-demo":
        raise ValueError("Unsupported referral")
    if linked:
        import carbon
        report = carbon.read()
    else:
        report = json.loads((root / "pgx.json").read_text())
    if withhold:
        for call in report["genes"]:
            call.pop("phenotype", None)
    variant = json.loads((root / "variant.json").read_text())
    return {"status": classify(report, subject), "variant": reported_variant(variant, subject)}


def run(mode, role, *args):
    if mode not in ("linked", "snapshot") or role not in ("life", "mail", "genome", "atlas"):
        raise ValueError("Unsupported worker")
    root = Path("/vault") / role
    sys.path.insert(0, str(root))
    linked = mode == "linked"
    if role == "life" and not args:
        return care(root, linked)
    if role == "life" and args == ("course",):
        return json.loads(Path("/sandbox/course.json").read_text())
    if role == "mail" and not args:
        return parse_receipt((root / "receipt.eml").read_bytes())
    if role == "genome" and len(args) == 3 and args[2] in ("check", "withhold"):
        return genetics(root, linked, *args[:2], withhold=args[2] == "withhold")
    if role == "atlas" and not args:
        if linked:
            import atlas
            return atlas.read()
        return json.loads((root / "pathways.json").read_text())
    raise ValueError("Unsupported operation")


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:])))

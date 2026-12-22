"""One synthetic Carbon DeCoder pgx_result_v1 check. Never infer a phenotype."""

import argparse
import json
from pathlib import Path

SOURCE = "https://www.ema.europa.eu/en/medicines/human/referrals/codeine-containing-medicines"


def check(report: dict, subject: str, ingredient: str) -> dict:
    if ingredient.strip().casefold() != "codeine":
        return {
            "status": "out_of_scope",
            "message": "Only codeine is covered by this check. No safety assessment was made.",
            "source": SOURCE,
        }

    return notification(classify(report, subject))


def classify(report, subject):
    if (subject != "mark-demo" or not isinstance(report, dict)
            or report.get("schema") != "pgx_result_v1"
            or report.get("sample_id") != subject
            or not isinstance(report.get("genes"), list)):
        return "unresolved"

    calls = [g for g in report["genes"] if isinstance(g, dict) and g.get("gene") == "CYP2D6"]
    if len(calls) != 1:
        return "unresolved"

    call = calls[0]
    caller = call.get("specialized_caller")
    if (call.get("call_status") != "called"
            or not isinstance(caller, str) or not caller.strip()
            or call.get("structural_status") != "provided_by_specialized_caller"
            or call.get("ambiguity") != []
            or call.get("missing_defining_positions") != []
            or call.get("phenotype") != "ultrarapid metabolizer"):
        return "unresolved"

    return "alert"


def notification(status):
    if status == "unresolved":
        return {
            "status": "unresolved",
            "message": "Mark, this check cannot establish whether the codeine warning applies. "
                       "Consult your doctor before taking codeine.",
            "source": SOURCE,
        }
    if status != "alert":
        raise ValueError("Invalid PGx decision")
    return {
        "status": "alert",
        "message": "Mark, consult your doctor before taking codeine. "
                   "Your report identifies you as a CYP2D6 ultrarapid metabolizer. "
                   "Your body can convert codeine to morphine unusually fast, "
                   "which can dangerously slow your breathing.",
        "source": SOURCE,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("subject")
    parser.add_argument("ingredient")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        report = {}
    print(json.dumps(check(report, args.subject, args.ingredient)))

"""One fictional Christmas Eve. No live inbox, medical account or messaging channel."""

import argparse
from contextlib import contextmanager, ExitStack
import json
from pathlib import Path
import re
import secrets
import subprocess

from agents import request
from case_map import assemble, render
from intake import dialogue
from pgx import notification

ROOT = Path(__file__).resolve().parent
ROLES = ("life", "mail", "genome", "atlas")


def source_paths(mode):
    # Test the same files from every role, including adapter entry points.
    if mode == "linked":
        care = ["health.json", "scenario.json", "apps/api/app/main.py"]
        genome = ["mark-demo.tsv", "apps/api/app/core/mtdna_pgx.py"]
        atlas = ["apps/api/app/data/atlas-reactions-v1.sqlite",
                 "apps/api/app/data/physiology-atlas-v1.json"]
    else:
        care, genome, atlas = ["day.json"], ["pgx.json"], ["pathways.json"]
    paths = {"life": care + ["health.py"], "mail": ["receipt.eml"],
             "genome": genome + ["variant.json", "carbon.py"], "atlas": atlas + ["atlas.py"]}
    return {role: [f"/vault/{role}/{name}" for name in names] for role, names in paths.items()}


def valid_finding(role, args, data):
    if role == "life" and args == ("course",):
        return type(data) is bool
    if not isinstance(data, dict):
        return False
    if role == "life":
        flags = {"check_in", "wearable_sample", "hba1c", "ldl"}
        days = data.get("days_since_checkup")
        return (data.keys() == flags | {"days_since_checkup"}
                and all(type(data[k]) is bool for k in flags)
                and (days is None or type(days) is int and 0 < days <= 36525))
    if role == "mail":
        return (data.keys() == {"subject", "ingredient", "event_id"}
                and data["subject"] == "mark-demo"
                and isinstance(data["ingredient"], str)
                and re.fullmatch("[a-z]{3,32}", data["ingredient"]) is not None
                and isinstance(data["event_id"], str)
                and re.fullmatch("rx-[0-9]{8}-[0-9]{4}", data["event_id"]) is not None)
    if role == "genome":
        return (data.keys() == {"status", "variant"} and data["status"] in ("alert", "unresolved")
                and type(data["variant"]) is bool)
    if role == "atlas":
        return (data.keys() == {"CYP2D6", "CYP3A4", "UGT2B7"}
                and all(isinstance(p, dict) and p.keys() == {"name", "id", "count"}
                        and p["name"] in ("Xenobiotics", "Glucuronidation")
                        and p["id"] in ("R-HSA-211981", "R-HSA-156588")
                        and type(p["count"]) is int and 0 < p["count"] < 100000
                        for p in data.values()))
    return False


def finding(worker, mode, role, *args):
    data = json.loads(worker("/app/worker.py", mode, role, *args))
    if not valid_finding(role, args, data):
        raise ValueError(f"Unexpected {role} output; refusing handoff.")
    return data


def shell(*args, timeout=60):
    return subprocess.run(["openshell", "sandbox", *args], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, check=True, timeout=timeout).stdout


@contextmanager
def sandbox(role, run, tag):
    name = f"th-{role}-{run}"
    shell("create", "--name", name, "--policy", str(ROOT / "policies" / f"{role}.yaml"),
          "--from", f"total-health:{tag}", "--no-auto-providers", "--detach",
          "--", "sleep", "1800", timeout=240)
    print(f"OpenShell / {role}: {name}", flush=True)

    def execute(*args):
        return shell("exec", name, "--", "python3", "-B", *args).strip()

    try:
        yield execute
    finally:
        shell("delete", name)


def deny(worker, role, path):
    # No bytes printed. ENOENT, CLI failure or a successful open must fail the run.
    outcome = worker("-c", """
import errno, sys
try:
    with open(sys.argv[1], 'rb'):
        print('UNEXPECTED ACCESS')
except PermissionError as exc:
    print(errno.errorcode[exc.errno])
""", path)
    if outcome != "EACCES":
        raise RuntimeError(f"Isolation check failed for {role}: {outcome}")
    print(f"DENIED / {role} opening {path}: {outcome}", flush=True)


def verify(workers, mode):
    print("Source and isolation checks. No model or OpenClaw turns.")
    allowed = denied = 0
    for owner, paths in source_paths(mode).items():
        for path in paths:
            workers[owner]("-c", "import sys; open(sys.argv[1], 'rb').close()", path)
            print(f"ALLOWED / {owner} opening {path}")
            allowed += 1
            for role, worker in workers.items():
                if role != owner:
                    deny(worker, role, path)
                    denied += 1
    print(f"Isolation: {allowed} owner opens, {denied} cross-role denials (EACCES).")

    summary = finding(workers["life"], mode, "life")
    if not all(summary.values()):
        raise RuntimeError("Missing demo checkup or wearable evidence")
    print("life / check-in, wearable sample and overdue follow-up confirmed")
    event = finding(workers["mail"], mode, "mail")
    print("mail / structured purchase:", event["ingredient"])
    course = finding(workers["life"], mode, "life", "course")
    print("life / reported course overlaps:", course)
    for operation, expected in (("check", "alert"), ("withhold", "unresolved")):
        result = finding(workers["genome"], mode, "genome", event["subject"],
                         event["ingredient"], operation)
        print(f"genome / {operation} phenotype: {result['status']}")
        if result != {"status": expected, "variant": True}:
            raise RuntimeError("Unexpected demo PGx or variant finding")
        if operation == "check":
            original = result
    atlas = finding(workers["atlas"], mode, "atlas")
    print("atlas / Reactome 97 matches:", {gene: row["count"] for gene, row in atlas.items()})
    case = assemble(notification(original["status"]), course, original["variant"], atlas, mode)
    levels = [signal["level"] for signal in case["signals"]]
    if levels != ["alert", "alert", "context"]:
        raise RuntimeError("Unexpected demo pathway findings")
    print("Combined result:", ", ".join(levels))


def christmas(life, mail, genome, atlas, mode):
    paths = source_paths(mode)
    day = dialogue(finding(life, mode, "life"))
    for row in day:
        print(f"{row['speaker']}: {row['text']}", flush=True)
        if row.get("topic") == "reminder_reply":
            reminder = request("companion",
                               "Mark was offered a checkup reminder. DEFER if he declines "
                               "or is unclear. DRAFT_REMINDER only if he explicitly agrees.",
                               {"reply": row["text"]}, ["DEFER", "DRAFT_REMINDER"])
            if reminder == "DRAFT_REMINDER":
                print("Draft only: follow up on your care plan after Christmas.")

    # The receipt is a new event, independent of the wellness reminder.
    event = finding(mail, mode, "mail")
    deny(mail, "mail", paths["genome"][0])
    registered = life("-c", """
import json, sys
event = json.loads(sys.argv[1])
with open('/sandbox/purchases.jsonl', 'x') as ledger:
    ledger.write(json.dumps(event) + '\\n')
print(event['event_id'])
""", json.dumps(event))
    if registered != event["event_id"]:
        raise RuntimeError("Purchase not registered")
    print("Purchase registered (not ingestion):", registered, event["ingredient"], flush=True)
    route = request("case manager",
                    "For a new prescription purchase, refer to pharmacogenomics. "
                    "A dismissed wellness reminder is unrelated. For wellness events defer.",
                    {"event": "prescription purchase", "ingredient": event["ingredient"]},
                    ["REFER_PGX", "DEFER_REMINDER"])
    if route != "REFER_PGX":
        raise RuntimeError("Purchase not referred. Manual review required.")
    deny(life, "life", paths["genome"][0])

    action = request("pharmacogenomics",
                     "Select the available report check for the referred ingredient. "
                     "Only codeine is supported. Otherwise return OUT_OF_SCOPE.",
                     {"ingredient": event["ingredient"]}, ["CHECK_CODEINE", "OUT_OF_SCOPE"])
    if (action == "CHECK_CODEINE") != (event["ingredient"] == "codeine"):
        raise RuntimeError("Ingredient and tool do not match. Manual review required.")
    if action == "OUT_OF_SCOPE":
        print("Not covered. No safety assessment was made.")
        return

    deny(genome, "genome", paths["mail"][0])
    deny(genome, "genome", paths["life"][0])
    deny(genome, "genome", paths["atlas"][0])
    facts = finding(genome, mode, "genome", event["subject"], event["ingredient"], "check")
    result = notification(facts["status"])
    course = finding(life, mode, "life", "course")
    deny(atlas, "atlas", paths["genome"][0])
    deny(atlas, "atlas", paths["life"][0])
    reference = finding(atlas, mode, "atlas")
    case = assemble(result, course, facts["variant"], reference, mode)
    status = "alert" if any(s["level"] == "alert" for s in case["signals"]) else "unresolved"
    print(f"Private notification preview / {status}: {case['message']}", flush=True)
    for signal in case["signals"]:
        print(f"{signal['gene']} / {signal['level']}: {signal['label']} — {signal['pathway']['name']}")
    render(case)
    print("Evidence:", result["source"])
    if result["status"] == "alert":
        print("Story only / Mark calls his doctor. The doctor confirms the concern "
              "and selects another pain medicine.")


def run(verify_only, linked):
    tag = "linked" if linked else "demo"
    mode = "linked" if linked else "snapshot"
    print("Synthetic data / source mode:", mode)
    run_id = secrets.token_hex(4)
    with ExitStack() as stack:
        workers = {r: stack.enter_context(sandbox(r, run_id, tag)) for r in ROLES}
        if verify_only:
            verify(workers, mode)
        else:
            christmas(**workers, mode=mode)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true", help="Check sources and isolation without OpenClaw.")
    cli.add_argument("--linked", action="store_true", help="Use the image built from local applications.")
    args = cli.parse_args()
    try:
        run(args.verify, args.linked)
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"OpenShell command failed ({error.returncode}); manual review required.")
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as error:
        raise SystemExit(f"Check incomplete; manual review required. {error}")

"""One fictional Christmas Eve. No live inbox, medical account or messaging channel."""

import argparse
from contextlib import contextmanager, ExitStack
import json
from pathlib import Path
import secrets
import subprocess

from agents import request

ROOT = Path(__file__).resolve().parent
REPORT = "/vault/genome/pgx.json"
MAIL = "/vault/mail/receipt.eml"
DAY = "/vault/life/day.json"


def shell(*args, timeout=60):
    return subprocess.run(["openshell", "sandbox", *args], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, check=True, timeout=timeout).stdout


@contextmanager
def sandbox(role, run):
    name = f"th-{role}-{run}"
    shell("create", "--name", name, "--policy", str(ROOT / "policies" / f"{role}.yaml"),
          "--from", "total-health:demo", "--no-auto-providers", "--detach",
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


def verify(workers):
    print("Isolation test only. No model or OpenClaw turns.")
    for role, worker in workers.items():
        for owner, path in {"mail": MAIL, "genome": REPORT, "life": DAY}.items():
            if role == owner:
                worker("-c", "import sys; open(sys.argv[1], 'rb').close()", path)
                print(f"ALLOWED / {role} opening {path}")
            else:
                deny(worker, role, path)

    # Counterfactual: same patient, same genotype, different evidence availability.
    genome = workers["genome"]
    event = json.loads(workers["mail"]("/app/intake.py", "receipt", MAIL))
    genome("-c", """
import json
with open('/vault/genome/pgx.json') as f:
    data = json.load(f)
data['genes'][0].pop('phenotype', None)
with open('/sandbox/no-call.json','w') as f:
    json.dump(data, f)
""")
    for path, expected in [(REPORT, "alert"), ("/sandbox/no-call.json", "unresolved")]:
        result = json.loads(genome("/app/pgx.py", path, event["subject"], event["ingredient"]))
        print(f"Evidence check / {path}: {result['status']}")
        if result["status"] != expected:
            raise RuntimeError(f"Expected {expected} for the original demo fixtures.")


def christmas(life, mail, genome):
    day = json.loads(life("/app/intake.py", "day", DAY))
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
    event = json.loads(mail("/app/intake.py", "receipt", MAIL))
    deny(mail, "mail", REPORT)
    registered = life("-c", """
import json, sys
event = json.loads(sys.argv[1])
with open('/sandbox/purchases.jsonl', 'x') as ledger:
    ledger.write(json.dumps(event) + '\\n')
print(event['event_id'])
""", json.dumps(event))
    print("Purchase registered (not ingestion):", registered, event["ingredient"], flush=True)
    route = request("case manager",
                    "For a new prescription purchase, refer to pharmacogenomics. "
                    "A dismissed wellness reminder is unrelated. For wellness events defer.",
                    {"event": "prescription purchase", "ingredient": event["ingredient"]},
                    ["REFER_PGX", "DEFER_REMINDER"])
    if route != "REFER_PGX":
        raise RuntimeError("Purchase not referred. Manual review required.")
    deny(life, "life", REPORT)

    action = request("pharmacogenomics",
                     "Select the available report check for the referred ingredient. "
                     "Only codeine is supported. Otherwise return OUT_OF_SCOPE.",
                     {"ingredient": event["ingredient"]}, ["CHECK_CODEINE", "OUT_OF_SCOPE"])
    if (action == "CHECK_CODEINE") != (event["ingredient"] == "codeine"):
        raise RuntimeError("Ingredient and tool do not match. Manual review required.")
    if action == "OUT_OF_SCOPE":
        print("Not covered. No safety assessment was made.")
        return

    deny(genome, "genome", MAIL)
    result = json.loads(genome("/app/pgx.py", REPORT, event["subject"], event["ingredient"]))
    print(f"Private notification preview / {result['status']}: {result['message']}", flush=True)
    print("Evidence:", result["source"])
    if result["status"] == "alert":
        print("Story only / Mark calls his doctor. The doctor confirms the concern "
              "and selects another pain medicine.")


def run(verify_only):
    run_id = secrets.token_hex(4)
    with ExitStack() as stack:
        workers = {r: stack.enter_context(sandbox(r, run_id)) for r in ("life", "mail", "genome")}
        if verify_only:
            verify(workers)
        else:
            christmas(**workers)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true", help="Run the real OpenShell controls only.")
    try:
        run(cli.parse_args().verify)
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"OpenShell failed; check incomplete. {error.stderr[-900:]}")
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as error:
        raise SystemExit(f"Check incomplete; manual review required. {error}")

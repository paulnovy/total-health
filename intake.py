"""Local intake for Mark's synthetic watch, care plan and pharmacy mailbox."""

import argparse
import json
import re
from datetime import date
from email import policy
from email.errors import MessageError
from email.parser import BytesParser
from pathlib import Path


def parse_receipt(raw: bytes) -> dict:
    """Recognize a purchase, not ingestion. Fixture headers are not authentication."""
    mail = BytesParser(policy=policy.strict).parsebytes(raw)
    expected = {
        "From": "receipts@pharmacy.example",
        "To": "mark@demo.example",
        "Subject": "Prescription purchase receipt",
        "Content-Type": 'text/plain; charset="us-ascii"',
        "Content-Transfer-Encoding": "7bit",
    }
    if mail.get("Content-Disposition") or any(
        mail.get_all(key) != [value] for key, value in expected.items()
    ):
        raise ValueError("Unexpected message envelope")

    # Match the entire structured body. No keyword scans or free text in the handoff.
    receipt = re.fullmatch(
        r"Receipt-ID: (rx-[0-9]{8}-[0-9]{4})\r?\n"
        r"Status: purchased\r?\n"
        r"Active ingredient: ([a-z]{3,32})(?:\r?\n)?",
        mail.get_content(),
    )
    if not receipt:
        raise ValueError("Invalid purchase record")
    return {"subject": "mark-demo", "ingredient": receipt[2], "event_id": receipt[1]}


def day_events(day: dict) -> list:
    """Replay two independent triggers; only Mark's replies come from the fixture."""
    events = []
    watch = day["watch"]
    if "heart_bpm" in watch:
        pulse = f"Heart rate: {watch['heart_bpm']} bpm at {watch['heart_at']}. "
    else:
        pulse = ""
    if watch["stress_score"] >= watch["check_in_at"]:
        events.extend([
            {"speaker": "Watch", "text": pulse + f"Separate stress signal: {watch['stress_score']}/100."},
            {"speaker": "OpenClaw", "text": "Hey Mark, your watch flagged a spike. How are you doing?"},
            {"speaker": "Mark", "text": day["mark"]["check_in_reply"]},
        ])

    plan = day["care_plan"]
    today = date.fromisoformat(day["today"])
    last = date.fromisoformat(plan["last_checkup"])
    due = date.fromisoformat(plan["follow_up_due"])
    if last < due < today:
        markers = " and ".join(plan["markers"])
        events.extend([
            {"speaker": "OpenClaw", "text": (
                f"It's been {(today - last).days} days since your last checkup. "
                f"Your clinician's follow-up for {markers} is overdue. "
                "Want a reminder after Christmas?"
            )},
            {"speaker": "Mark", "topic": "reminder_reply", "text": day["mark"]["reminder_reply"]},
        ])
    return events


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", choices=("receipt", "day"))
    cli.add_argument("path", type=Path)
    args = cli.parse_args()
    try:
        if args.source == "receipt":
            result = parse_receipt(args.path.read_bytes())
        else:
            result = day_events(json.loads(args.path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError, MessageError):
        cli.error("Input unavailable or not a recognized demo record")
    print(json.dumps(result))

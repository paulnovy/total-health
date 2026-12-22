"""Replay fictional Mark's checkup, reported medication and watch upload through Health Records."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile


def replay(api: Path, root: Path) -> dict:
    # Set every storage path before importing the application. No network listener.
    db = root / "mark.sqlite"
    os.environ.update(
        DATABASE_URL=f"sqlite:///{db}",
        HEALTH_STORAGE_DIR=str(root / "documents"),
        HEALTH_SETTINGS_DIR=str(root / "settings"),
        HEALTH_IMAGING_DIR=str(root / "imaging"),
        HEALTH_TERMINOLOGY_DB=str(root / "terminology.sqlite"),
    )
    sys.path.insert(0, str(api))
    from alembic import command
    from alembic.config import Config
    from fastapi.testclient import TestClient
    from app.core.auth import hash_password
    from app.db import database
    from app.db.auth_models import Account
    from app.main import app

    if database.engine.url.database != str(db):
        raise RuntimeError("Refusing to use anything other than the temporary database")
    command.upgrade(Config(str(api / "alembic.ini")), "head")
    fixture = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    password = secrets.token_urlsafe(24)
    with database.SessionLocal.begin() as session:
        session.add(Account(id="mark-demo", username="mark", password_hash=hash_password(password),
                            created_at="2026-12-24T10:00:00Z"))

    headers = {"X-Requested-With": "health-records"}
    base = "/api/v1/health-records"
    with TestClient(app, base_url="https://testserver", headers=headers) as owner:
        owner.post("/api/v1/auth/login", json={"username": "mark", "password": password}).raise_for_status()
        profile = owner.post(base + "/profiles", json={"name": "Mark (synthetic)"}).raise_for_status().json()
        path = base + "/profiles/" + profile["id"]
        for observation in fixture["observations"]:
            owner.post(path + "/observations", json=observation).raise_for_status()
        labs = owner.get(path + "/observations").raise_for_status().json()["items"]
        if len(labs) != len(fixture["observations"]) or len({row["collected_at"] for row in labs}) != 1:
            raise RuntimeError("Expected one synthetic checkup with all observations")

        clinical = path + "/clinical-records"
        owner.post(clinical, json=fixture["medication"]).raise_for_status()
        query = {"record_type": "medication", "medication_status": "current"}
        med, = owner.get(clinical, params=query).raise_for_status().json()["items"]
        # Current use has no actual stop date. The fixture records a planned end in the schedule.
        planned = date.fromisoformat(med["schedule"].removeprefix("Planned through "))
        if med["basis"] != "reported_use" or not med["start_date"] <= med["status_as_of"] <= planned.isoformat():
            raise RuntimeError("Expected reported use during the planned course")

        grant = owner.post(path + "/connections", json={"name": "Synthetic phone"}).raise_for_status().json()
        # A separate client ensures the device never receives the owner's session cookie.
        with TestClient(app, headers=headers) as phone:
            phone.headers["Authorization"] = "Bearer " + grant["token"]
            for expected in ("inserted", "unchanged"):
                result = phone.post(base + "/device-sync", json={"records": [fixture["wearable"]]})
                if result.raise_for_status().json()[expected] != 1:
                    raise RuntimeError(f"Device sync expected one {expected} record")
            denied = phone.get(path + "/observations").status_code
            if denied != 401:
                raise RuntimeError("Upload-only device grant did not receive the expected 401")

        readings = owner.get(path + "/wearables?kind=heart_rate").raise_for_status().json()
        if readings["total"] != 1:
            raise RuntimeError("Expected one heart-rate record after replay")
        sample, = readings["items"][0]["data"]["samples"]
    database.engine.dispose()
    return {
        "last_checkup": labs[0]["collected_at"],
        "markers": sorted(row["analyte_raw"] for row in labs),
        "medications": [{"ingredient": med["substance"], "start": med["start_date"], "end": planned.isoformat(), "as_of": med["status_as_of"]}],
        "heart_bpm": sample["bpm"],
        "heart_at": sample["time"],
        "write_only_check": denied,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("health_records", type=Path, help="Local Health Records source checkout")
    api = cli.parse_args().health_records.resolve() / "apps/api"
    if not (api / "app/main.py").is_file():
        cli.error("Health Records API checkout not found")
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(replay(api, Path(work))))

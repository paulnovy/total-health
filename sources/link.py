"""Compile the synthetic inputs with the original applications into a clean build context."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".local/linked"


def read(adapter, checkout, python=sys.executable):
    # Both projects have a top-level 'app' package. Keep their imports separate.
    result = subprocess.run([python, "-IB", str(ROOT / "sources" / adapter), str(checkout)],
                            check=True, stdout=subprocess.PIPE, text=True)
    return json.loads(result.stdout)


def export(path, data):
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def link(projects):
    api = projects / "health-records"
    health = read("health.py", api, api / "apps/api/.venv/bin/python")
    genome = read("carbon.py", projects / "wgs-cockpit")
    atlas = read("atlas.py", api)
    day = json.loads((ROOT / "sources/scenario.json").read_text())
    day["care_plan"].update(last_checkup=health["last_checkup"], markers=health["markers"])
    day["watch"].update(heart_bpm=health["heart_bpm"], heart_at=health["heart_at"])
    day["medications"] = health["medications"]
    # Only the small fictional projections and demo workers enter the build.
    export("fixtures/life/day.json", day)
    export("fixtures/genome/pgx.json", genome)
    export("fixtures/pathways.json", atlas)
    for name in ("Dockerfile", ".dockerignore", "intake.py", "pgx.py", "case_map.py",
                 "fixtures/mail/receipt.eml", "fixtures/genome/variant.json"):
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, OUT / name)
    print("Health Records: lab history and medication read back from disposable SQLite.")
    print("Health Connect: inserted, replay unchanged; lab read HTTP", health["write_only_check"])
    print("Carbon DeCoder:", genome["provenance"]["parser"], "(fictional outside call)")
    print("Pathways: Reactome 97", {g: p["count"] for g, p in atlas.items()})
    print("Ready: docker build -t total-health:linked .local/linked")


if __name__ == "__main__":
    link(Path(sys.argv[1]).resolve())

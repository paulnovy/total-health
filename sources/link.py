"""Stage pinned application code for a private Docker build. Never run adapters here."""
import filecmp
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

OUT = Path(__file__).resolve().parents[1] / ".local/upstream"
HEALTH = ("health-records", "fd0f844179fea2960bfa55d4de346c0f654840ea")
CARBON = ("wgs-cockpit", "bf9e5010435d09f43fdba3123318afdc72973a9f")
PACKAGES = {
    "life": (HEALTH, [
        "app/*.py", "alembic/*.py", "alembic.ini", "requirements.lock",
    ]),
    "genome": (CARBON, [
        "app/__init__.py", "app/core/__init__.py", "app/core/mtdna_pgx.py",
        "app/core/advanced_genomics.py", "app/core/hla_resources.py",
    ]),
    "atlas": (HEALTH, [
        "app/__init__.py", "app/core/__init__.py", "app/core/health_atlas.py",
        "app/core/health_atlas_reactions.py", "app/data/atlas-reactions-v1.sqlite",
        "app/data/physiology-atlas-v1.json",
    ]),
}


def stage(projects, root):
    for role, ((repo, pin), paths) in PACKAGES.items():
        # Git pathspec '*' includes nested directories. Keep the index in Atlas only.
        specs = ["apps/api/" + name for name in paths]
        if role == "life":
            specs.append(":(exclude)apps/api/app/data")
        data = subprocess.check_output([
            "git", "--no-replace-objects", "-C", projects / repo, "archive",
            "--format=tar", pin, "--", *specs,
        ])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for entry in archive:
                if entry.isdir():
                    continue
                path = Path(entry.name)
                if not entry.isfile() or path.is_absolute() or ".." in path.parts:
                    raise ValueError(f"Unexpected archive member: {path}")
                target = root / role / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(entry).read())


def matches(staged):
    if OUT.is_symlink() or not OUT.is_dir():
        return False
    expected = {p.relative_to(staged) for p in staged.rglob("*")}
    if expected != {p.relative_to(OUT) for p in OUT.rglob("*")}:
        return False
    return all(not (OUT / p).is_symlink() and
               ((OUT / p).is_dir() if (staged / p).is_dir() else
                filecmp.cmp(staged / p, OUT / p, shallow=False)) for p in expected)


def link(projects):
    OUT.parent.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
        staged = Path(tmp) / "upstream"
        stage(projects, staged)
        if OUT.exists() or OUT.is_symlink():
            if not matches(staged):
                raise SystemExit("Unexpected contents in .local/upstream; move it aside and retry.")
        else:
            staged.rename(OUT)
    print("Pinned source staged in .local/upstream. No adapters executed.")


if __name__ == "__main__":
    link(Path(sys.argv[1]).resolve())

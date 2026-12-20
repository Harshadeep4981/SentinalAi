"""Create a clean source archive for local demo preparation; it is not deployment approval."""
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "release" / "sentinel-ai-demo-source-20261220.zip"
EXCLUDED_PREFIXES = (".git/", ".aws/", ".vscode/", ".venv/", "private-specs/", "evaluation/labels/",
    "fixtures/evaluation/", "fixtures/held_out/", "frontend/node_modules/", "frontend/dist/",
    "data/", ".verification/", "release/", "__pycache__/")
EXCLUDED_NAMES = {".env", "phase5-synthetic-evaluation.json", "phase5-evaluation-freeze.json"}

def main():
    result = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, check=True, capture_output=True, text=True)
    paths = sorted({line.replace("\\", "/") for line in result.stdout.splitlines() if line.strip()})
    selected = []
    for name in paths:
        if name in EXCLUDED_NAMES or any(name.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
            continue
        path = ROOT / name
        if path.is_file():
            selected.append((name, path))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUTPUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for name, path in selected:
            archive.write(path, name)
    with zipfile.ZipFile(OUTPUT) as archive:
        names = archive.namelist()
        forbidden = [name for name in names if (name == ".env" or name.endswith((".sqlite", ".sqlite3", ".db", ".pem", ".key")) or name.startswith("credentials")) or name.startswith(("private-specs/", "evaluation/labels/", "fixtures/evaluation/", "fixtures/held_out/", ".aws/"))]
        if forbidden:
            raise SystemExit(f"Forbidden files included: {forbidden}")
    print(f"Created {OUTPUT.relative_to(ROOT)} with {len(selected)} files; secrets, private specs and evaluation ground truth excluded")

if __name__ == "__main__":
    main()

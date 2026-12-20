"""Create a portable source archive without local data, dependencies, or secrets."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
files = ["app.py", "game.py", "run_local.py", "run_tests.py", "package_release.py", "requirements.txt", "README.md", "DESIGN.md", "VALIDATION.md", "Start Game.cmd", "manual-questions-template.csv", ".gitignore", ".streamlit/config.toml", ".streamlit/secrets.example.toml"]
target = root.parent / "survey-showdown.zip"
with ZipFile(target, "w", ZIP_DEFLATED) as archive:
    paths = [root / name for name in files]
    paths += list((root / "frontend").glob("*"))
    paths += list((root / "tests").glob("*.py"))
    for path in paths:
        archive.write(path, "survey-showdown/" + path.relative_to(root).as_posix())
print(f"Created {target}")

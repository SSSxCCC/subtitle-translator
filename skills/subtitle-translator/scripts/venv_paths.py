import sys
from pathlib import Path


def venv_python(skill_dir, name):
    venv = Path(skill_dir).resolve() / name
    candidate = venv / "Scripts" / "python.exe"
    if candidate.exists():
        return candidate
    return Path(sys.executable)

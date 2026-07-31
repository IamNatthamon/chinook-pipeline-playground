import sys
from pathlib import Path


def add_repo_to_path() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    for path in (repo_root, repo_root / "api"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))

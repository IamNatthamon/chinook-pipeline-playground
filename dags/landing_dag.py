from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

from airflow.sdk import Variable, dag, task
from airflow.sdk.exceptions import AirflowSkipException

from _common import add_repo_to_path

REPO_ROOT = Path(__file__).resolve().parent.parent
LANDING_DIR = REPO_ROOT / "landing"
UNMATCHED_DIR = LANDING_DIR / "unmatched"


@dag(
    dag_id="landing_dag",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["agentic_data_platform"],
)
def landing_dag():
    @task
    def scan_landing() -> list[str]:
        LANDING_DIR.mkdir(parents=True, exist_ok=True)
        files = [
            f.name
            for f in LANDING_DIR.iterdir()
            if f.is_file() and f.suffix.lstrip(".") in ("csv", "json")
        ]
        if not files:
            raise AirflowSkipException("No files to process in landing/.")
        return files

    @task
    def route_file(filename: str) -> dict:
        add_repo_to_path()
        from core.utils.registry.mapping import get_dataset

        rules = Variable.get("landing_mapping_rules", deserialize_json=True, default=[])
        matched = _match_rule(filename, rules)

        if matched is None:
            _move_unmatched(filename)
            return {"filename": filename, "status": "unmatched"}

        dataset = get_dataset(matched["dst_prefix"])
        if dataset is None:
            _move_unmatched(filename)
            return {"filename": filename, "status": "unmatched", "reason": "no dataset registered"}

        base_path = REPO_ROOT / dataset["config"].get("base_path", "")
        ext = filename.rsplit(".", 1)[-1]
        dest = base_path / f"{dataset['resource']}.{ext}"
        src = LANDING_DIR / filename

        if _already_landed(src, dest):
            src.unlink()
            return {"filename": filename, "status": "skipped", "dest": str(dest)}

        base_path.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        return {"filename": filename, "status": "moved", "dest": str(dest)}

    route_file.expand(filename=scan_landing())


def _match_rule(filename: str, rules: list[dict]) -> dict | None:
    for rule in rules:
        if not filename.startswith(rule.get("src_prefix", "")):
            continue
        if re.search(rule["pattern"], filename):
            return rule
    return None


def _move_unmatched(filename: str) -> None:
    UNMATCHED_DIR.mkdir(parents=True, exist_ok=True)
    shutil.move(str(LANDING_DIR / filename), str(UNMATCHED_DIR / filename))


def _already_landed(src: Path, dest: Path) -> bool:
    if not dest.exists():
        return False
    return src.stat().st_size == dest.stat().st_size


landing_dag()

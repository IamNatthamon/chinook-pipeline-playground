import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))

from database import SessionLocal
from models.metadata import DatasetRegistry

POSTGRES_DATASETS = [
    "album",
    "artist",
    "customer",
    "invoice",
    "invoice_line",
    "media_type",
    "playlist",
    "playlist_track",
    "track",
]


def seed() -> None:
    with SessionLocal() as db:
        for name in POSTGRES_DATASETS:
            config = {"transform_module": f"core.transform.modules.{name}"}
            row = db.query(DatasetRegistry).filter_by(name=name).one_or_none()
            if row is None:
                row = DatasetRegistry(name=name, source_type="postgres", resource=name, config=config)
                db.add(row)
            else:
                row.source_type = "postgres"
                row.resource = name
                row.config = config
            print(f"registered {name}")
        db.commit()


if __name__ == "__main__":
    seed()

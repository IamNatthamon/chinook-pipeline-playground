from database import SessionLocal
from models.metadata import DatasetRegistry


def list_datasets() -> list[dict]:
    with SessionLocal() as db:
        return [_to_dict(row) for row in db.query(DatasetRegistry).all()]


def get_dataset(name: str) -> dict | None:
    with SessionLocal() as db:
        row = db.query(DatasetRegistry).filter_by(name=name).one_or_none()
        return _to_dict(row) if row else None


def _to_dict(row: DatasetRegistry) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "source_type": row.source_type,
        "resource": row.resource,
        "config": row.config or {},
    }

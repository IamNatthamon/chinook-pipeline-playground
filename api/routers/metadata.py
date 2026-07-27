import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from adapters.base import SourceAdapter
from adapters.postgres_adapter import PostgresAdapter
from core.metadata import register_dataset
from database import get_db
from models.metadata import ColumnCatalog, DatasetRegistry
from schemas.metadata import DatasetOut, DatasetSchemaOut, RegisterDatasetIn

router = APIRouter(prefix="/metadata", tags=["Metadata"])


def get_adapter() -> SourceAdapter:
    return PostgresAdapter()


@router.get("/datasets", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)):
    return db.query(DatasetRegistry).order_by(DatasetRegistry.name).all()


@router.get("/datasets/{name}/schema", response_model=DatasetSchemaOut)
def get_dataset_schema(name: str, db: Session = Depends(get_db)):
    dataset = db.query(DatasetRegistry).filter_by(name=name).one_or_none()
    if dataset is None:
        raise HTTPException(status_code=404, detail=f"Dataset '{name}' is not registered")

    columns = (
        db.query(ColumnCatalog)
        .filter_by(dataset_id=dataset.id)
        .order_by(ColumnCatalog.column_name)
        .all()
    )
    return {"dataset": dataset, "columns": columns}


@router.post("/datasets/{resource}/register", response_model=DatasetOut)
def register(
    resource: str,
    body: RegisterDatasetIn = RegisterDatasetIn(),
    adapter: SourceAdapter = Depends(get_adapter),
    db: Session = Depends(get_db),
):
    try:
        register_dataset(adapter, resource, name=body.name, description=body.description)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return db.query(DatasetRegistry).filter_by(name=body.name or resource).one()

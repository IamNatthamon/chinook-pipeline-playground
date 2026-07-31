from adapters.base import SourceAdapter
from database import SessionLocal
from models.metadata import ColumnCatalog, DatasetRegistry, SchemaSnapshot


def register_dataset(
    adapter: SourceAdapter,
    resource: str,
    *,
    name: str | None = None,
    source_type: str = "postgres",
    description: str | None = None,
) -> dict:
    name = name or resource
    schema = adapter.get_schema(resource)

    with SessionLocal() as db:
        dataset = db.query(DatasetRegistry).filter_by(name=name).one_or_none()
        if dataset is None:
            dataset = DatasetRegistry(
                name=name, source_type=source_type, resource=resource, description=description
            )
            db.add(dataset)
            db.flush()
        else:
            dataset.resource = resource
            dataset.source_type = source_type
            if description is not None:
                dataset.description = description

        _sync_columns(db, dataset, schema["columns"])
        db.add(SchemaSnapshot(dataset_id=dataset.id, snapshot=schema))
        db.commit()

        return {
            "id": dataset.id,
            "name": dataset.name,
            "resource": dataset.resource,
            "column_count": len(schema["columns"]),
        }


def diff_schema(adapter: SourceAdapter, resource: str, *, name: str | None = None) -> dict:
    name = name or resource

    with SessionLocal() as db:
        dataset = db.query(DatasetRegistry).filter_by(name=name).one_or_none()
        if dataset is None:
            return {"resource": resource, "has_drift": False, "added": [], "removed": [], "changed": []}
        registered = {col.column_name: _column_summary_of(col) for col in dataset.columns}

    current = {col["name"]: _column_summary(col) for col in adapter.get_schema(resource)["columns"]}

    added = sorted(set(current) - set(registered))
    removed = sorted(set(registered) - set(current))
    changed = [
        {"column": col_name, "from": registered[col_name], "to": current[col_name]}
        for col_name in sorted(set(current) & set(registered))
        if current[col_name] != registered[col_name]
    ]

    return {
        "resource": resource,
        "has_drift": bool(added or removed or changed),
        "added": added,
        "removed": removed,
        "changed": changed,
    }


def _sync_columns(db, dataset: DatasetRegistry, columns: list[dict]) -> None:
    existing = {col.column_name: col for col in dataset.columns}
    seen = set()

    for col in columns:
        seen.add(col["name"])
        summary = _column_summary(col)
        current = existing.get(col["name"])

        if current is None:
            db.add(
                ColumnCatalog(
                    dataset_id=dataset.id,
                    column_name=col["name"],
                    data_type=summary["type"],
                    nullable=summary["nullable"],
                    is_primary_key=summary["primary_key"],
                )
            )
        elif _column_summary_of(current) != summary:
            current.data_type = summary["type"]
            current.nullable = summary["nullable"]
            current.is_primary_key = summary["primary_key"]
            current.version += 1

    for col_name, current in existing.items():
        if col_name not in seen:
            db.delete(current)


def _column_summary(column: dict) -> dict:
    return {"type": column["type"], "nullable": column["nullable"], "primary_key": column["primary_key"]}


def _column_summary_of(column: ColumnCatalog) -> dict:
    return {"type": column.data_type, "nullable": column.nullable, "primary_key": column.is_primary_key}

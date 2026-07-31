from database import SessionLocal
from models.metadata import LineageEdge


def get_or_create_lineage_id(
    source: str,
    target: str,
    *,
    source_column: str | None = None,
    target_column: str | None = None,
    edge_type: str = "pipeline_run",
) -> int:
    with SessionLocal() as db:
        edge = (
            db.query(LineageEdge)
            .filter_by(
                source_dataset=source,
                source_column=source_column,
                target_dataset=target,
                target_column=target_column,
            )
            .one_or_none()
        )
        if edge is None:
            edge = LineageEdge(
                source_dataset=source,
                source_column=source_column,
                target_dataset=target,
                target_column=target_column,
                edge_type=edge_type,
            )
            db.add(edge)
            db.commit()
            db.refresh(edge)
        return edge.id


def create_lineage_entry(
    source: str,
    target: str,
    *,
    status: str,
    reason: str | None = None,
    source_column: str | None = None,
    target_column: str | None = None,
    edge_type: str = "pipeline_run",
) -> int:
    lineage_id = get_or_create_lineage_id(
        source,
        target,
        source_column=source_column,
        target_column=target_column,
        edge_type=edge_type,
    )
    with SessionLocal() as db:
        edge = db.get(LineageEdge, lineage_id)
        formatted = f"{status}: {reason}" if reason else status
        edge.reason = formatted[:500]
        db.commit()
        return edge.id

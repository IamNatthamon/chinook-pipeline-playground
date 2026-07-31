from core.utils.etc.data_standardizer import (
    assert_non_negative,
    cast_column_types,
    normalize_whitespace_and_nulls,
)


def init_transform(ctx: dict) -> dict:
    ctx["rows"] = []
    return ctx


def update_transform(ctx: dict, adapter, resource: str) -> dict:
    schema = adapter.get_schema(resource)
    rows = []
    for row in adapter.fetch(resource, limit=1000):
        row = cast_column_types(normalize_whitespace_and_nulls(row), schema)

        try:
            assert_non_negative(row, "total")
        except ValueError as exc:
            raise ValueError(f"invoice row {row.get('invoice_id')}: {exc}") from exc

        rows.append(row)
    ctx["rows"] = rows
    return ctx


def finalize_transform(ctx: dict) -> dict:
    ctx["row_count"] = len(ctx["rows"])
    del ctx["rows"]
    return ctx

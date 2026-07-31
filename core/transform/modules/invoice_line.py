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

        quantity = row.get("quantity")
        if quantity is not None and quantity <= 0:
            raise ValueError(
                f"invoice_line row {row.get('invoice_line_id')}: quantity must be > 0, got {quantity}"
            )

        try:
            assert_non_negative(row, "unit_price")
        except ValueError as exc:
            raise ValueError(f"invoice_line row {row.get('invoice_line_id')}: {exc}") from exc

        rows.append(row)
    ctx["rows"] = rows
    return ctx


def finalize_transform(ctx: dict) -> dict:
    ctx["row_count"] = len(ctx["rows"])
    del ctx["rows"]
    return ctx

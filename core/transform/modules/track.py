from core.utils.etc.data_standardizer import cast_column_types, normalize_whitespace_and_nulls


def init_transform(ctx: dict) -> dict:
    ctx["rows"] = []
    return ctx


def update_transform(ctx: dict, adapter, resource: str) -> dict:
    schema = adapter.get_schema(resource)
    rows = []
    for row in adapter.fetch(resource, limit=1000):
        row = cast_column_types(normalize_whitespace_and_nulls(row), schema)

        milliseconds = row.get("milliseconds")
        if milliseconds is not None:
            total_seconds = milliseconds // 1000
            row["duration_formatted"] = f"{total_seconds // 60}:{total_seconds % 60:02d}"

        rows.append(row)
    ctx["rows"] = rows
    return ctx


def finalize_transform(ctx: dict) -> dict:
    ctx["row_count"] = len(ctx["rows"])
    del ctx["rows"]
    return ctx

from core.utils.etc.data_standardizer import cast_column_types, normalize_whitespace_and_nulls


def init_transform(ctx: dict) -> dict:
    ctx["rows"] = []
    return ctx


def update_transform(ctx: dict, adapter, resource: str) -> dict:
    schema = adapter.get_schema(resource)
    ctx["rows"] = [
        cast_column_types(normalize_whitespace_and_nulls(row), schema)
        for row in adapter.fetch(resource, limit=1000)
    ]
    return ctx


def finalize_transform(ctx: dict) -> dict:
    ctx["row_count"] = len(ctx["rows"])
    del ctx["rows"]
    return ctx

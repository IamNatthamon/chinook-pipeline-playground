import re

from core.utils.etc.data_standardizer import cast_column_types, normalize_whitespace_and_nulls

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def init_transform(ctx: dict) -> dict:
    ctx["rows"] = []
    return ctx


def update_transform(ctx: dict, adapter, resource: str) -> dict:
    schema = adapter.get_schema(resource)
    rows = []
    for row in adapter.fetch(resource, limit=1000):
        row = cast_column_types(normalize_whitespace_and_nulls(row), schema)

        email = row.get("email")
        if email and not EMAIL_PATTERN.match(email):
            raise ValueError(f"customer row {row.get('customer_id')}: invalid email '{email}'")

        if row.get("country"):
            row["country"] = row["country"].title()
        if row.get("state"):
            row["state"] = row["state"].upper()

        rows.append(row)
    ctx["rows"] = rows
    return ctx


def finalize_transform(ctx: dict) -> dict:
    ctx["row_count"] = len(ctx["rows"])
    del ctx["rows"]
    return ctx

import importlib

from adapters.base import SourceAdapter
from core.utils.lineage.metadata import create_lineage_entry


def run(adapter: SourceAdapter, dataset: dict) -> dict:
    name = dataset["name"]
    resource = dataset["resource"]
    module_path = (dataset.get("config") or {}).get("transform_module")

    if not module_path:
        raise ValueError(f"Dataset '{name}' has no transform_module configured")

    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError as exc:
        raise ImportError(f"Dataset '{name}': transform module '{module_path}' not found") from exc

    ctx = {"dataset": name, "resource": resource}

    try:
        ctx = module.init_transform(ctx)
        ctx = module.update_transform(ctx, adapter, resource)
        ctx = module.finalize_transform(ctx)
    except Exception as exc:
        create_lineage_entry(f"file:{resource}", name, status="failed", reason=str(exc))
        raise

    create_lineage_entry(f"file:{resource}", name, status="success")
    return ctx

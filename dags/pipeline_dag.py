from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from airflow.sdk import dag, task
from airflow.sdk.exceptions import AirflowSkipException

from _common import add_repo_to_path

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_adapter(dataset: dict):
    from adapters.file_adapter import FileAdapter
    from adapters.postgres_adapter import PostgresAdapter

    source_type = dataset["source_type"]
    if source_type == "postgres":
        return PostgresAdapter()
    if source_type == "file":
        base_path = dataset["config"].get("base_path")
        if not base_path:
            raise ValueError(f"Dataset '{dataset['name']}' has source_type=file but no config.base_path")
        return FileAdapter(str(REPO_ROOT / base_path))
    raise ValueError(f"Unknown source_type '{source_type}' for dataset '{dataset['name']}'")


@dag(
    dag_id="pipeline_dag",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["agentic_data_platform"],
)
def pipeline_dag():
    @task
    def list_datasets() -> list[dict]:
        add_repo_to_path()
        from core.utils.registry.mapping import list_datasets as load_datasets

        datasets = load_datasets()
        if not datasets:
            raise AirflowSkipException("No datasets registered.")
        return datasets

    @task
    def validate_schema(dataset: dict) -> dict:
        add_repo_to_path()
        from core.metadata import diff_schema, register_dataset

        adapter = build_adapter(dataset)
        drift = diff_schema(adapter, dataset["resource"], name=dataset["name"])
        register_dataset(
            adapter, dataset["resource"], name=dataset["name"], source_type=dataset["source_type"]
        )
        return {"dataset": dataset, "drift": drift}

    @task(
        retries=3,
        retry_delay=timedelta(seconds=10),
        retry_exponential_backoff=True,
        max_active_tis_per_dag=15,
    )
    def transform(validated: dict) -> dict:
        add_repo_to_path()
        from core.transform.driver import run as run_driver

        dataset = validated["dataset"]
        adapter = build_adapter(dataset)
        result = run_driver(adapter, dataset)
        return {
            "dataset": dataset["name"],
            "has_drift": validated["drift"]["has_drift"],
            "result": result,
        }

    transform.expand(validated=validate_schema.expand(dataset=list_datasets()))


pipeline_dag()

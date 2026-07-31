# Agentic Data Platform — Project Summary

## 1. What this project demonstrates

`Agentic Data Platform` is a metadata-driven, schema-agnostic data pipeline: onboarding a
new dataset means adding a config row and a small pluggable module, never
editing the orchestration or driver code. The same generic machinery -
adapter, driver, lineage, schema-registry - runs unmodified whether the
dataset lives in Postgres or arrives as a flat file. This is proven
concretely, not just claimed: all 11 Chinook tables run through the pipeline
today, 9 of them via a Postgres adapter and 2 (`employee`, `genre`) via a
local-file adapter, using the exact same driver and DAGs. Schema drift
detection, validation failures, and least-privilege database access have all
been exercised against real data, not mocked.

## 2. Architecture

Three-stage flow, one direction:

```
landing/ (raw files)
      │
      ▼
dags/landing_dag.py        — scans landing/, matches filename against
                              Airflow Variable `landing_mapping_rules`
                              (regex + prefix), moves matched files into
                              a dataset's configured base_path as
                              {resource}.{csv|json}. Unmatched → landing/unmatched/.
      │
      ▼
dags/pipeline_dag.py       — .expand()s over every row in dataset_registry:
                              1) validate_schema: builds the right adapter,
                                 calls register_dataset() + diff_schema()
                                 (core/metadata.py)
                              2) transform: calls core/transform/driver.py
      │
      ▼
core/transform/driver.py   — generic dispatcher: resolves dataset["config"]
                              ["transform_module"], importlib.import_module()s
                              it, calls init_transform(ctx) → update_transform
                              (ctx, adapter, resource) → finalize_transform(ctx),
                              writes a lineage_edge row (success/failed) either way
      │
      ▼
core/transform/modules/*.py — one file per dataset, all exposing the same
                               3-function signature
```

**Source Adapter pattern** (`api/adapters/base.py` defines the contract):
- `api/adapters/postgres_adapter.py` — reflects table structure at runtime via
  SQLAlchemy `inspect()`, never hardcodes column names
- `api/adapters/file_adapter.py` — reads CSV or flat-list JSON from a
  configured `base_path`, infers types by sampling values

Both implement the same three methods: `fetch(resource, limit)`,
`get_schema(resource)`, `health()`. Nothing downstream (registry, driver,
API) knows or cares which one it's talking to.

**Shared utilities** (`core/utils/`) - imported by leaf modules, never
reimplemented locally:
- `schema/schema_extractor.py` — file schema/type inference
- `lineage/metadata.py` — `create_lineage_entry()`, `get_or_create_lineage_id()`
- `registry/mapping.py` — reads `dataset_registry` rows
- `etc/data_standardizer.py` — `normalize_whitespace_and_nulls()`,
  `cast_column_types()`, `assert_non_negative()`

**Metadata store** (`metadata_store/`, Postgres schema `metadata`, managed by
Alembic): `dataset_registry` (name, source type, resource, JSONB `config`
holding `base_path`/`transform_module`), `column_catalog` (current known
columns per dataset), `schema_snapshot` (point-in-time schema JSON),
`lineage_edge` (source → target, status, reason).

**Schema drift**: `core/metadata.py`'s `diff_schema()` compares a live
`get_schema()` call against what's already in `column_catalog`, returning
added/removed/changed columns. It reports drift; it does not block anything
downstream from running.

## 3. What's actually implemented right now

All 11 Chinook tables are registered in `dataset_registry`:

| Dataset | Adapter | Transform logic tier |
|---|---|---|
| `employee` | file (`data/files/employee.csv`) | Deep — derives `full_name` |
| `genre` | file (`data/files/genre.json`) | Baseline + validation — `name` must not be empty |
| `customer` | postgres | Deep — email format validation, `country`/`state` casing normalization |
| `invoice` | postgres | Deep — `total` must be non-negative (via `assert_non_negative`) |
| `track` | postgres | Deep — derives `duration_formatted` (mm:ss) from `milliseconds` |
| `invoice_line` | postgres | Baseline + validation — `quantity > 0`, `unit_price >= 0` (unit_price via `assert_non_negative`) |
| `album`, `artist`, `media_type`, `playlist`, `playlist_track` | postgres | Baseline only — `normalize_whitespace_and_nulls()` + `cast_column_types()`, no invented rules (all 5 modules are byte-identical) |

**Database access is least-privilege, not superuser**, as of the
`airflow_pipeline` Postgres role (migration `7a4d449afb30`):
- `SELECT`-only on every Chinook table (schema `public`)
- `SELECT`/`INSERT`/`UPDATE` (no `DELETE`, no `DROP`) on the `metadata` schema
- Not a superuser, no `CREATEDB`, no `CREATEROLE`

This role is used at runtime by the API and by Airflow (root `.env` /
`api/.env`). Alembic migrations run under a **separate** connection
(`metadata_store/.env`, superuser) - see `metadata_store/README.md` for why
these are deliberately not the same connection.

## 4. Tech stack

Confirmed from `api/requirements.txt`, `docker-compose.yaml`, and installed
versions - nothing here is assumed:

- **Python** 3.11 (local/API), 3.13 (Airflow's own image)
- **FastAPI** 0.116.1, **Uvicorn** (`uvicorn[standard]`)
- **SQLAlchemy** 2.0.43 (Core + ORM, no separate ORM-per-Chinook-table - only
  the `metadata` schema has declarative models)
- **Pydantic** 2.13.4 / **pydantic-settings**
- **psycopg2-binary** (Postgres driver - not `psycopg`/psycopg3)
- **Alembic** 1.18.5
- **PostgreSQL 16** (`postgres:16` image) - two instances: one for Chinook +
  `metadata` schema (`agentic-data-platform-postgres`), one for Airflow's own internal
  metadata DB (`postgres` service)
- **Apache Airflow 3.2.2** (`apache/airflow:3.2.2`), CeleryExecutor,
  `airflow.sdk` TaskFlow API throughout (not `airflow.decorators`/2.x style)
- **Redis** 7.2 (Celery broker)
- **Docker Compose** for orchestrating all of the above

Not present anywhere in the repo: Spark, Iceberg, MinIO/S3, MongoDB/DocumentDB.

## 5. What's been tested/verified

These were run interactively against the real stack (not persisted as
automated test files - there is no `tests/` directory in this repo today):

- **Full 11-dataset pipeline through real Airflow** (not just local Python
  calls): triggered `pipeline_dag`, confirmed all `validate_schema` and
  `transform` task instances succeed, confirmed a `lineage_edge` row per
  dataset.
- **Schema drift detection**: this bullet previously claimed `diff_schema()`
  was verified detecting drift - that was imprecise. What was actually
  observed was `column_catalog` correctly reflecting a new schema, which is
  `register_dataset()`'s job, not `diff_schema()`'s. A later re-verification
  pass found `validate_schema` (`dags/pipeline_dag.py`) called
  `register_dataset()` (syncs `column_catalog` to the live schema) **before**
  `diff_schema()` (compares live schema against `column_catalog`) - so the
  comparison was structurally against a state just overwritten to match the
  present, guaranteeing zero reported drift regardless of whether the schema
  had actually changed. Fixed by reordering (`diff_schema()` now runs first,
  reading the *previous* recorded state, before `register_dataset()` syncs
  it) and by making `diff_schema()` return a clean "no prior state" result
  instead of raising on a dataset's first-ever registration. Re-verified for
  real after the fix: adding a column to `employee.csv` and re-running
  `pipeline_dag` returned `{"has_drift": true, "added": ["hire_source"], ...}`
  from `validate_schema`'s own task output; removing it again correctly
  returned `{"has_drift": true, "removed": ["hire_source"], ...}`. Separately
  found (not yet fixed): `register_dataset()`'s column sync issues a `DELETE`
  on `metadata.column_catalog` when a column is removed, which the
  least-privilege `airflow_pipeline` role cannot do (no `DELETE` grant on the
  `metadata` schema, by design - see §7) - this blocks the *task* from
  completing (though `diff_schema()` itself computes the correct result
  before that point). Needs a decision: a narrow `DELETE` grant scoped to
  just `column_catalog` (not `lineage_edge` or Chinook tables), or a
  soft-delete redesign of `_sync_columns()`.
- **Landing idempotency**: placed a byte-identical duplicate file into
  `landing/`, ran `landing_dag`, confirmed it's skipped (not re-copied,
  destination file's mtime unchanged) rather than silently overwritten.
- **Failure → retry → lineage, verified end-to-end**: deliberately set a
  real `invoice.total` to a negative value, triggered `pipeline_dag` through
  Airflow, confirmed the `transform` task instance retried (per its
  `retries=3` config) and ultimately landed in Airflow's `failed` state (not
  `success`), and confirmed `lineage_edge` recorded the failure reason.
  Reverted the row and re-confirmed a clean `success` run afterward.
- **Validation rules, tested against deliberately invalid rows** (via a fake
  adapter, not touching real data): invalid email format (`customer`),
  negative `total` (`invoice`), `quantity <= 0` and negative `unit_price`
  (`invoice_line`), empty `name` (`genre`) - all correctly raised `ValueError`
  naming the offending row.
- **Least-privilege role, attack-tested**: under the `airflow_pipeline` role,
  attempted `DELETE` and `DROP TABLE` against a Chinook table and `DELETE`
  against `metadata.lineage_edge` - all three rejected with
  `InsufficientPrivilege`.
- **Migration/runtime connection separation**: after switching the runtime
  `.env` files to the restricted role, ran a real throwaway DDL migration
  (add column → confirm → downgrade → confirm removed) through the separate
  `metadata_store/.env` connection, confirming migrations still have genuine
  DDL power independent of the now-restricted runtime credentials.
- **Full reconciliation audit**: every prior architecture/naming/behavior
  decision (file locations, `driver.py`'s exact re-raise behavior, adapter
  scope, DB grants, migration scoping) was re-checked against the live repo
  rather than trusted from memory - found clean, with the DB-role item
  resolved by the work above.

## 6. Self-Healing (Part 2) readiness

Self-Healing itself has not been built - no healing logic, no Spark. An
audit was run to check whether Phase 1's current design (adapters,
`driver.py`, `dataset_registry`, `lineage_edge`) leaves clean extension
points for it later, checking: failure classification, per-dataset retry
strategy pluggability, whether the adapter interface leaks a pandas
assumption, whether schema-drift response is interceptable before a
transform runs, whether `dataset_registry.config` (JSONB) has room to grow,
and whether historical failure data is queryable.

The audit's detailed pass/fail findings are **not currently persisted
anywhere in this repo** - they exist only in prior conversation output, not
as a committed file. Two structural facts from that audit are independently
verifiable against the code/schema as of this writing and are called out
below as known limitations rather than reconstructed from memory. If the
full audit write-up is wanted as a repo artifact, it should be re-run and
saved explicitly.

## 7. Known issues / not yet done

- **No automated test suite.** Everything in "What's been tested/verified"
  above was run interactively against the real stack, not captured as
  scripts - there is no `tests/` directory in this repo today.
- **`lineage_edge` has no run history.** `LineageEdge` has a
  `UniqueConstraint` on `(source_dataset, source_column, target_dataset,
  target_column)`, and `create_lineage_entry()` (`core/utils/lineage/metadata.py`)
  upserts that same row on every run. There is exactly one row per dataset,
  always the most recent outcome - a question like "how many times has
  dataset X failed in its last N runs" can't be answered today; that data
  isn't retained, not just unindexed.
- **Retry policy is identical for every dataset.** `retries=3` with
  exponential backoff (`dags/pipeline_dag.py`) is set once on the `transform`
  task and applies uniformly across all dynamically-mapped dataset instances
  - Airflow's built-in retry mechanism doesn't vary per mapped item, so a
  future per-dataset or per-failure-type retry policy would need either
  custom retry handling inside `driver.py` or restructuring the task, not
  just a config addition.
- **Postgres superuser access - resolved, no longer open.** Runtime (API +
  Airflow) now runs as the least-privilege `airflow_pipeline` role; only
  Alembic migrations use a privileged connection, and that connection is
  intentionally separate (`metadata_store/.env`). This was an open item in
  an earlier pass and is now closed.
- **`register_dataset()` can't sync a removed column under the
  least-privilege role.** `_sync_columns()` (`core/metadata.py`) issues a
  `DELETE` on `metadata.column_catalog` when a column disappears from a
  dataset's live schema; `airflow_pipeline` has no `DELETE` grant on the
  `metadata` schema (§5's least-privilege test deliberately verifies this
  for `lineage_edge`, and the same grant applies schema-wide). Surfaced
  while re-verifying schema drift detection: `diff_schema()` itself still
  computes the correct result before this point, but the `validate_schema`
  task then fails on this `DELETE`, so `column_catalog` is left one run
  stale for the removed column until manually cleaned up. Not fixed here -
  needs a decision (narrow `DELETE` grant on just `column_catalog`, vs.
  redesigning `_sync_columns()` to soft-delete via an `UPDATE`).

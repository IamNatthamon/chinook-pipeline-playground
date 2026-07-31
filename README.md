# Agentic Data Platform

A metadata-driven, schema-agnostic data pipeline — onboarding a new dataset
means adding a config row and a small pluggable module, never editing
orchestration or driver code.

A prior project (a Self-Healing Synthea pipeline) broke every time its data
source changed, because schema assumptions were hardcoded into every layer —
ingestion, transform, and healing logic all knew about one specific schema.
`Agentic Data Platform` is built to avoid that coupling: all 11 Chinook tables run through
the exact same driver and DAGs today — 9 from Postgres, 2 from local
CSV/JSON files — with zero core-code differences between them.

```mermaid
flowchart TD
    A["landing/<br/>raw files"] --> B["dags/landing_dag.py<br/>match filename, move into base_path"]
    B --> C["dags/pipeline_dag.py<br/>.expand() over dataset_registry"]
    C --> D["validate_schema<br/>postgres_adapter.py / file_adapter.py<br/>register_dataset() + diff_schema()"]
    D --> E["core/transform/driver.py<br/>generic dispatcher"]
    E --> F["core/transform/modules/*.py<br/>init_transform → update_transform → finalize_transform"]
    F --> G[("lineage_edge<br/>success / failed")]
```

Metadata lives in a Postgres schema called `metadata` (`metadata_store/`,
managed by Alembic): `dataset_registry`, `column_catalog`, `schema_snapshot`,
`lineage_edge`.

Full architecture detail, the dataset-by-dataset breakdown, and everything
that's been tested: **[docs/PROJECT_SUMMARY.md](docs/PROJECT_SUMMARY.md)**.

## Features

- Onboard a new dataset by adding a `dataset_registry` row + a transform
  module (`init_transform` / `update_transform` / `finalize_transform`) —
  no changes to `driver.py` or either DAG, proven across 11 real tables.
- Same pipeline code runs against Postgres and local files interchangeably,
  via a shared `SourceAdapter` interface (`fetch`, `get_schema`, `health`).
- Schema drift detection on every run (`diff_schema()`), reported not
  blocking — the pipeline keeps going and records what changed.
- Least-privilege database access: the runtime pipeline connection can only
  `SELECT` Chinook's tables and `SELECT`/`INSERT`/`UPDATE` the metadata
  schema — no superuser, verified by attempting `DELETE`/`DROP` and
  confirming Postgres rejects it.
- Idempotent landing: re-dropping an already-processed file is detected and
  skipped, not silently re-copied.

## Tech stack

- Python 3.11 (API/local), Airflow's own image runs 3.13
- FastAPI 0.116.1 + Uvicorn, SQLAlchemy 2.0.43, Pydantic 2.13.4 / pydantic-settings
- psycopg2-binary, Alembic 1.18.5
- PostgreSQL 16 (two instances — Chinook + `metadata` schema, and Airflow's own internal DB)
- Apache Airflow 3.2.2, CeleryExecutor, `airflow.sdk` TaskFlow API
- Redis 7.2 (Celery broker), Docker Compose

Full detail (and what's explicitly *not* in this repo — Spark, Iceberg,
MinIO, Mongo): [docs/PROJECT_SUMMARY.md](docs/PROJECT_SUMMARY.md#4-tech-stack).

## Quick Start

Needs Docker + Docker Compose, and Python 3.11+ locally (the API and Alembic
run outside Docker — there's no pinned interpreter file, this is what's
actually been tested).

There are deliberately **three** `.env` files, not one — a security
decision, not incidental setup. Runtime (API + Airflow) uses a
least-privilege `airflow_pipeline` role (`SELECT`-only on Chinook,
`SELECT`/`INSERT`/`UPDATE` on the `metadata` schema); Alembic migrations use
a separate superuser connection, since that restricted role has no
`CREATE`/`ALTER` privileges by design. None of the three are committed
(gitignored) — copy each `.env.example` and fill in your local values:

| File | Copy from | Used by |
|---|---|---|
| `.env` (root) | `.env.example` | Airflow containers (`env_file` in `docker-compose.yaml`) — `airflow_pipeline` role, over the internal Docker network |
| `api/.env` | `api/.env.example` | API server (local) — same `airflow_pipeline` role |
| `metadata_store/.env` | `metadata_store/.env.example` | Alembic only — superuser |

Verified end-to-end while writing this README:

```bash
# 1. Bring up Postgres (x2), Redis, and Airflow (Celery)
docker compose up -d

# 2. Python deps, for the API and Alembic (run locally, not in Docker)
pip install -r api/requirements.txt

# 3. Copy the three .env.example files above to .env, fill in real values,
#    then run migrations (creates the airflow_pipeline role + metadata schema)
cd metadata_store && alembic upgrade head && cd ..

# 4. Register the 9 Postgres-backed datasets
#    (employee/genre are file-backed and already seeded by their config)
python metadata_store/seed_datasets.py

# 5. Run the API
cd api && uvicorn app:app --reload
```

Airflow's web UI is at `http://localhost:8080` (default login `airflow` /
`airflow`, set via `_AIRFLOW_WWW_USER_USERNAME`/`PASSWORD` if you want to
change it) — trigger `landing_dag` and `pipeline_dag` from there, or:

```bash
docker exec <airflow-worker-container> airflow dags trigger pipeline_dag
```

API routes (a metadata/catalog API, not a data API — it never proxies
Chinook's actual rows): `GET /health`, `GET /metadata/datasets`,
`GET /metadata/datasets/{name}/schema`,
`POST /metadata/datasets/{resource}/register`.

## Roadmap / current progress

| Item | Status | Notes |
|---|---|---|
| **Phase 1** — adapters, driver, lineage, security | ✅ Done | All 11 Chinook tables running, attack- and failure-tested — [detail](docs/PROJECT_SUMMARY.md#5-whats-been-testedverified) |
| **Impact Analyzer** | ⬜ Not started | `lineage_edge` has the raw edge data; no graph-traversal logic exists yet, not even a rule-based version |
| **Requirement Traceability** | ⬜ Not started | No table or logic exists today — an earlier `requirement_map` table was dropped in a scope cut and never recreated |
| **Knowledge Graph** | ⬜ Not started | Optional Phase 3 item, not yet in progress |
| **Chatbot / AI Copilot** | ⬜ Not started | Only raw material exists (`lineage_edge` is queryable via SQL) — no conversational interface or query-routing logic |
| **Self-Healing (Part 2)** | ⬜ Not started | A readiness audit was run against the current architecture (failure classification, per-dataset retry pluggability, adapter engine-agnosticism, schema-drift interceptability, config extensibility, failure-history queryability) — see [PROJECT_SUMMARY.md §6](docs/PROJECT_SUMMARY.md#6-self-healing-part-2-readiness) for what it covered |

## Known Issues / Next Steps

- **No automated test suite.** Every verification so far (schema drift,
  idempotent re-runs, failure→retry→lineage, least-privilege rejection
  tests) was run interactively against the real stack, not captured as
  scripts, and there's no `tests/` directory yet. *Next: add a `pytest`
  suite, replacing the interactive verification this has relied on.*
- **`lineage_edge` keeps no run history** — one row per dataset, always
  overwritten with the latest outcome, so "how many times has X failed
  recently" isn't answerable today. *Next: this needs to become an
  append-only history rather than a per-dataset current-state row — likely
  the first real prerequisite for Part 2 (Self-Healing).*
- **Retry policy is identical for every dataset** — Airflow's `retries=3` is
  set once on the `transform` task. *Next: per-dataset retry policy, one of
  the extension points named in the Self-Healing readiness audit.*
- **`api/Dockerfile` exists but isn't wired into `docker-compose.yaml`** —
  the API runs locally via `uvicorn`, not as a container, today. *Next:
  wire it in so the API runs in the same stack as everything else.*

## Author

**Natthamon** — [@IamNatthamon](https://github.com/IamNatthamon)

---

Full architecture detail, the dataset-by-dataset breakdown, and everything
that's been tested: **[docs/PROJECT_SUMMARY.md](docs/PROJECT_SUMMARY.md)**.

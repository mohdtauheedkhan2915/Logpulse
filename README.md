# LogPulse — Real-Time Clickstream & Event Ingestion Pipeline

LogPulse is an incremental Data Engineering portfolio project that simulates how modern data platforms collect, validate, stream, store, process, and analyze e-commerce clickstream events.

> **Current Status:** Milestone 2 (Step 2.1) — Clickstream event schema and unit tests implemented.

---

## Architecture Overview

LogPulse is designed to grow progressively across milestones into a complete end-to-end pipeline:

```text
Synthetic Event Generator
        │
        ▼
FastAPI Ingestion API + Pydantic Validation
        │
        ▼
Apache Kafka (Topics, Partitions, Consumer Groups, Dead-Letter Topic)
        │
        ├──────────────────────────────┐
        ▼                              ▼
Raw Event Archive               Apache Spark Structured Streaming
(MinIO / S3 + Parquet)          (Validation, Deduplication, Aggregation)
        │                              │
        └──────────────┬───────────────┘
                       ▼
            Analytics Storage (PostgreSQL)
                       │
                       ▼
              Transformations (dbt)
                       │
                       ▼
           Orchestration (Apache Airflow)
```

---

## Planned Technology Stack (Introduced Progressively)

- **Milestone 1–2:** Python 3.12, `venv`, `pytest`, Git/GitHub
- **Milestone 3:** FastAPI, Pydantic
- **Milestone 4–5:** Apache Kafka, Docker & Docker Compose
- **Milestone 6:** MinIO (S3-compatible object storage), Apache Parquet
- **Milestone 7:** Apache Spark (Structured Streaming)
- **Milestone 8:** PostgreSQL, SQL, dbt
- **Milestone 9:** Apache Airflow
- **Milestone 10:** Prometheus, Grafana, GitHub Actions CI/CD

---

## Local Setup (Milestone 1)

1. Navigate to the project root:
   ```bash
   cd LogPulse
   ```
2. Create and activate the Python 3.12 virtual environment:
   ```bash
   /opt/homebrew/bin/python3.12 -m venv .venv
   source .venv/bin/activate
   ```
3. Install development/test dependencies:
   ```bash
   pip install -r requirements-dev.txt
   ```
4. Copy the example environment file (when needed):
   ```bash
   cp .env.example .env
   ```

---

## Project Structure

Folders are created progressively as each milestone's functionality is introduced:

```text
LogPulse/
├── docs/
│   └── PROJECT_PROGRESS.md
├── ingestion/
│   ├── __init__.py
│   └── schemas/
│       ├── __init__.py
│       └── clickstream_event.py
├── tests/
│   └── test_clickstream_event.py
├── .env.example
├── .gitignore
├── README.md
└── requirements-dev.txt
```

---

## Testing Instructions

Run the unit test suite from the project root:

```bash
.venv/bin/python -m pytest -v
```

---

## Known Limitations

- Pipeline components (event generator, ingestion API, Kafka, Spark, PostgreSQL, Airflow) are not implemented yet; only the foundational environment and documentation are in place.
- No performance benchmarks have been measured yet.

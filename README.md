# Is Colombia's open data actually updated?

A daily audit of every dataset on [datos.gov.co](https://www.datos.gov.co): does it update as often as it says it does, and did its columns change? Built for data journalists, researchers and anyone whose pipeline depends on Colombian open data.

**[See the live report](https://fabio-data.github.io/observatorio-datos-abiertos/)** (in Spanish) · [Download the status of every dataset (CSV)](https://fabio-data.github.io/observatorio-datos-abiertos/estado.csv)

![daily](https://github.com/Fabio-data/observatorio-datos-abiertos/actions/workflows/daily.yml/badge.svg)
![ci](https://github.com/Fabio-data/observatorio-datos-abiertos/actions/workflows/ci.yml/badge.svg)

## What the first snapshot found (2026-12-15)

- **80.2% of the 8,493 datasets are overdue** against the update frequency they declare.
- The median dataset declared as *annual* has gone 855 days without changes.
- *Casos positivos de COVID-19 en Colombia*, still declared as *daily*, has gone 1,062 days without changes. It is the most viewed overdue dataset on the portal.

Overdue does not always mean broken: many datasets were discontinued and nobody updated their metadata. That is still a problem for whoever relies on it.

## How it works

```mermaid
flowchart LR
    A[Socrata catalog API] -->|ingest.py, daily| B[(data/snapshots/<br>one Parquet file per day)]
    B --> C[dbt + DuckDB]
    C --> D[dataset_status]
    C --> E[schema_changes]
    D --> F[site.py]
    E --> F
    F --> G[GitHub Pages]
```

| Model | Grain |
|---|---|
| `stg_snapshots` | one row per dataset per snapshot date |
| `dataset_status` | one row per dataset in the latest snapshot, with `days_since_update` and `status` |
| `schema_changes` | one row per dataset and date where its columns or column types changed |

A dataset is overdue when it has gone longer without changes than its declared frequency plus a grace period. The rule lives in [`seeds/frequencies.csv`](seeds/frequencies.csv): 2 days for *Diaria*, 35 for *Mensual*, 380 for *Anual*.

## How it runs

- A GitHub Actions workflow runs every day at 06:17 (America/Bogota).
- `ingest.py` reads the whole catalog in one call to the [Socrata catalog API](https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&only=dataset&limit=1) and writes `data/snapshots/<date>.parquet`. Running it twice on the same day overwrites that day's file, so reruns are safe.
- If the API returns fewer datasets than it reports, the run fails instead of saving a partial snapshot.
- The snapshot is committed before dbt runs, so a failing test never costs a day of history: snapshots cannot be backfilled.
- dbt rebuilds every model from the raw snapshots on each run. No incremental state to corrupt.

## Data quality

`dbt build` runs on every push and every day:

- Unit tests for the overdue rule (including the boundary day) and for the column diff.
- `unique` and `not_null` on the dataset id, `accepted_values` on the status.

## Decisions

- **Snapshots live in git.** About 0.7 MB a day (zstd level 19), around 260 MB a year. Simple, free and versioned. Move them to object storage when the repo nears 1 GB.
- **One API call, not pagination.** The catalog has about 8,500 datasets and one call returns up to 10,000. The completeness check fails loudly when the portal outgrows it.
- **DuckDB reads the API directly.** No HTTP client and no pandas: `read_json` over HTTPS, then `COPY` to Parquet.

## What broke

Incidents get logged here: date, symptom, cause, fix, backfill.

## Cost: US$0

GitHub Actions and GitHub Pages are free for public repositories.

## Run it locally

```sh
uv sync
uv run python ingest.py
uv run dbt build
uv run python site.py
```

Stack: Python 3.12, DuckDB 2.0, dbt Core 1.12 with dbt-duckdb, GitHub Actions, GitHub Pages.

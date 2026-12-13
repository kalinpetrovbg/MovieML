<p align="center"><img src="assets/logo.svg" width="90" alt="MovieML logo"></p>

# MovieML

**Machine Learning Recommendation Engine**

A machine learning-powered movie recommendation platform featuring hybrid recommendation algorithms, semantic search, adaptive personalization and explainable recommendations.

MovieML is an independent ML engineering project. No LLMs, external AI APIs, inference subscriptions or token costs.

## Release status

**1.0.0 release candidate** — implementation includes the core roadmap. A production release requires passing CI, validated dataset provenance, measured benchmarks and a deployed demo. No benchmark or coverage claims are made without measurements.

## Run locally

Requires Python 3.11+ (CI targets 3.12).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000. API docs at /docs. SQLite and the bundled historical catalog are used by default. The first run builds local TF-IDF and latent semantic vectors; subsequent runs can load a trusted offline artifact.

## Model training and real ratings

The bundled legacy ratings have MovieLens identifiers; the bundled movie metadata uses TMDB identifiers. Direct numerical ID matching is invalid. The legacy ratings are **not used automatically**. Obtain ratings.csv and links.csv from the same verified MovieLens release (https://grouplens.org/datasets/movielens/), then run:

```bash
python -m app.train --ratings /path/to/ratings.csv --links /path/to/links.csv
uvicorn app.main:app
```

This imports explicitly mapped ratings, trains matrix factorization offline, writes artifacts/model.joblib and produces a measured chronological holdout report. Never load joblib artifacts from untrusted sources. Catalog updates can be imported with --movies and --credits using the existing CSV schema; poster_path is optional. Verify source licenses and attribution before publishing or redistributing datasets and posters.

Optional local transformer: install requirements-transformers.txt, provide a compatible **already downloaded** sentence-transformer directory with embedding dimension <=384 via TRANSFORMER_PATH and retrain. Default is local TF-IDF + latent semantic analysis (not a transformer). No network inference is required.

## PostgreSQL and pgvector

For a PostgreSQL deployment, create a local .env (do not commit it):

```dotenv
POSTGRES_PASSWORD=choose-a-local-password
DATABASE_URL=postgresql+psycopg://movieml:choose-a-local-password@db:5432/movieml
```

```bash
docker compose up --build
```

The database stores catalog records, ratings, anonymous feedback and vectors. Standalone semantic queries can use exact pgvector retrieval; hybrid ranking uses local NumPy vectors. The Docker default binds only to localhost. For an internet-facing deployment add TLS, authentication/abuse controls, backups and resource limits.

## Features

- Weighted popularity, TF-IDF content similarity, local semantic embeddings, sparse matrix factorization and weighted hybrid ranking.
- Movie DNA: like/dislike feedback updates an anonymous session profile, excluding rated movies.
- Explainable ranking: actual weighted contributions, not fabricated confidence percentages.
- ML Lab: precision, recall, NDCG, catalog coverage, diversity, collaborative RMSE, P95 latency and training time, displayed only when measured.
- Responsive browser demo and versioned REST API.
- Optional catalog poster paths; typographic fallback when posters are unavailable.

## Architecture

Browser → FastAPI → recommendation engine → SQLite or PostgreSQL/pgvector.

Offline pipeline: catalog and paired ratings/links → validation and mapping → training → trusted model artifact and evaluation report. The API does not retrain the collaborative model at request time.

## Tests

```bash
pytest --cov=app --cov-report=term-missing
```

See [roadmap](docs/ROADMAP.md). The new /api/v1 interface replaces the original prototype routes; the old implementation remains in Git history.

## Data

Historical movie metadata and ratings were inherited from the prototype. Original dataset versions, redistribution permissions and matching coverage must be verified before an external production launch. A current catalog requires an authorized import; the application does not claim live or complete coverage.

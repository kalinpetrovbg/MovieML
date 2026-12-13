<div align="center">

<img src="assets/logo.svg" width="96" alt="MovieML neural network logo">

# MovieML

### Machine Learning Recommendation Engine

*A machine learning-powered movie recommendation platform featuring hybrid recommendation algorithms, semantic search, adaptive personalization and explainable recommendations.*

[![Version](https://img.shields.io/badge/version-1.0.0--rc.1-8fd7d0?style=flat-square)](docs/ROADMAP.md)
[![CI](https://github.com/kalinpetrovbg/MovieML/actions/workflows/ci.yml/badge.svg?branch=production)](https://github.com/kalinpetrovbg/MovieML/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![ML](https://img.shields.io/badge/Machine%20Learning-local-8fd7d0?style=flat-square)

**[Features](#features) · [Architecture](#architecture) · [ML Lab](#ml-lab) · [Quick start](#quick-start) · [API](#rest-api) · [Roadmap](#roadmap)**

</div>

---

## Overview

MovieML combines classical information retrieval, latent semantic analysis, matrix factorization and adaptive user modeling into one independent recommendation platform.

**No LLMs. No external AI APIs. No token costs.** The default engine runs locally on CPU; optional locally installed transformer embeddings extend semantic retrieval without network inference.

> **Release status:** 1.0.0 release candidate. Core functionality is implemented. Production acceptance requires passing CI, validated dataset provenance, measured benchmarks and a deployed demo.

## Features

| Capability | Implementation |
|---|---|
| Semantic discovery | Natural-language search with TF-IDF + LSA or an optional local sentence transformer |
| Similar movies | Descriptions, genres, keywords, cast and directors |
| Collaborative filtering | Sparse centered-rating matrix factorization, trained offline on explicitly mapped ratings |
| Hybrid recommendations | Weighted combination of available signals |
| Movie DNA | Session-based taste profile built from likes and dislikes |
| Adaptive personalization | Signed feedback updates semantic preference vectors and latent user representations |
| Explainable recommendations | Actual per-signal weights, values and score contributions |
| ML Lab | Measured ranking quality, diversity, rating error and latency |
| Persistence | PostgreSQL + pgvector or local SQLite |
| Web application | Responsive discovery interface and optional poster images |
| Engineering | Versioned REST API, Docker, tests and GitHub Actions |

## Architecture

```mermaid
flowchart TD
    UI["MovieML Web Application"] --> API["FastAPI / REST API"]
    API --> H["Hybrid Recommendation Engine"]
    H --> S["Semantic retrieval / LSA or local transformer"]
    H --> C["Content similarity / TF-IDF"]
    H --> F["Collaborative filtering / matrix factorization"]
    H --> P["Weighted popularity"]
    U["Movie DNA / user feedback"] --> H
    API --> DB[("PostgreSQL + pgvector / SQLite")]
    DB --> U
    H --> DB
    D["Movie catalog + paired ratings and links"] --> T["Offline ingestion and training"]
    T --> DB
    T --> A["Trusted model artifact"]
    A --> H
    T --> E["Temporal holdout evaluation"]
    E --> L["ML Lab"]
    API --> L
```

The recommender avoids a dense all-pairs similarity matrix. Hybrid scoring uses local vectors, while standalone unfiltered semantic queries can use exact pgvector search. The collaborative model is loaded from an offline artifact rather than retrained for each request.

## Recommendation algorithms

| Engine | Method | Purpose |
|---|---|---|
| Popularity | Weighted rating | Cold-start baseline |
| Content | TF-IDF + cosine similarity | Lexical and metadata similarity |
| Semantic | Truncated SVD / LSA; optional local transformer | Semantic retrieval |
| Collaborative | Sparse SVD of centered ratings | Personalized preference estimation |
| Hybrid | Normalized weighted sum | Combined recommendation ranking |

### Weighted popularity

$$WR = \\frac{v}{v+m}R + \\frac{m}{v+m}C$$

Here, v is the vote count, R the movie's average rating, m the 90th percentile of vote counts (minimum one), and C the catalog mean rating.

### Hybrid ranking

![Hybrid engine default configuration](assets/hybrid-weights.svg)

$$score(i)=\\sum_{j\\in A} \\frac{w_j}{\\sum_{k\\in A}w_k}s_j(i)$$

A is the set of available signals. Unavailable signals are excluded; remaining weights are normalized. Default weights are configurable starting values, not learned optimal weights.

## Semantic movie discovery

Search for a mood, setting or theme rather than an exact title.

> A thought-provoking science fiction movie about space and time.

The engine converts the description into a local semantic vector, combines it with available preference signals, ranks the catalog, and applies explicit genre, year and runtime filters through the API. Natural-language constraints are not automatically parsed into structured filters.

## Movie DNA

![Illustrative Movie DNA profile](assets/movie-dna.svg)

Every like or dislike updates the signed preference profile. Movies already rated are excluded from future results. New users can discover movies using popularity or semantic search without an account.

## Explainable recommendations

![Illustrative explanation showing exact score contributions](assets/explainable-ranking.svg)

Every result exposes its actual score components. Explanations reflect the ranking calculation, rather than generated prose or fabricated confidence percentages.

## ML Lab

| Metric | Measurement |
|---|---|
| Precision@K | Fraction of the first K results that are relevant |
| Recall@K | Fraction of held-out relevant movies retrieved |
| NDCG@K | Ranking quality with logarithmic position discount |
| RMSE | Collaborative rating prediction error |
| Catalog coverage | Fraction of catalog exposed in recommendations |
| Diversity | Mean pairwise embedding distance within recommendations |
| P95 latency | 95th percentile of per-user ranking time |
| Training time | Offline evaluation model training duration |

The evaluator performs a chronological 80/20 split per selected user and considers ratings ≥4 relevant. Held-out ratings are not used in training for those users. It compares available popularity, semantic, collaborative and hybrid models using the same split. This is not a globally time-isolated split. Catalog popularity metadata may contain information from later dates.

**Actual benchmark results:** pending a verified paired ratings import and evaluation run. ML Lab reads the measured report; stale reports are rejected. No synthetic results are presented as measured performance.

## Quick start

Python 3.11+ (CI targets 3.12).

```bash
git clone https://github.com/kalinpetrovbg/MovieML.git
cd MovieML
git switch production
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open [localhost:8000](http://localhost:8000). On Windows PowerShell, activate with `.venv\\Scripts\\Activate.ps1`. The default SQLite setup uses the bundled historical catalog. Collaborative recommendations require the training step below.

### Train the models

MovieLens and TMDB use different ID systems. Obtain **ratings.csv and links.csv from the same verified MovieLens release** at [GroupLens](https://grouplens.org/datasets/movielens/). The inherited ratings are not automatically matched.

```bash
python -m app.train --ratings /path/to/ratings.csv --links /path/to/links.csv
uvicorn app.main:app
```

This imports explicitly mapped ratings, trains models, and creates a trusted local `artifacts/model.joblib` and an evaluation report. Never load untrusted joblib files.

To update the catalog, pass `--movies` and `--credits` with CSVs matching the existing schema. Optional `poster_path` enables poster images; otherwise cards use typographic placeholders.

For optional local transformer embeddings, install `requirements-transformers.txt`, set `TRANSFORMER_PATH` to an already downloaded compatible model directory (dimension ≤384), and retrain. The default LSA mode needs no transformer download.

### PostgreSQL + pgvector

Create an ignored local `.env`:

```dotenv
POSTGRES_PASSWORD=choose-a-local-password
DATABASE_URL=postgresql+psycopg://movieml:choose-a-local-password@db:5432/movieml
```

```bash
docker compose up --build
```

The default binds to localhost only. Public deployment requires TLS, backups, authentication or abuse controls, and a security review. Train in the same database while the web service is stopped, with a writable shared artifacts directory.

## REST API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Health check and catalog size |
| GET | /api/v1/info | Available models and catalog metadata |
| GET | /api/v1/movies | Title search |
| GET | /api/v1/movies/{movie_id} | Movie details |
| GET | /api/v1/recommend | Hybrid or individual recommendation methods |
| POST | /api/v1/feedback | Record session preference |
| GET | /api/v1/profile/{session_id} | Movie DNA |
| GET | /api/v1/lab | Measured offline evaluation |

```bash
curl 'http://localhost:8000/api/v1/recommend?q=space&method=hybrid&limit=5'
```

Interactive OpenAPI documentation: [Swagger UI](http://localhost:8000/docs) · [ReDoc](http://localhost:8000/redoc).

## Live demo and deployment

**[Open MovieML](https://movieml.kalin-petrov.com)** · [Automatic deployment guide](docs/DEPLOYMENT.md)

CI-gated pull-based deployment uses a systemd timer on EC2. Activation requires one-time server setup.

## Engineering

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI, Pydantic |
| ML & NLP | scikit-learn, SciPy, NumPy, optional Sentence Transformers |
| Data | Pandas, SQLAlchemy, PostgreSQL, pgvector, SQLite |
| Frontend | HTML, CSS, JavaScript |
| Delivery | Docker, GitHub Actions, Pytest |

```bash
pytest --cov=app --cov-report=term-missing
```

CI runs unit and integration tests, PostgreSQL vector checks, Docker build and application smoke checks. The versioned API replaces the prototype routes. Git history retains the original implementation.

## Roadmap

| Version | Milestone |
|---|---|
| 0.1 | Refactoring and correct dataset ID mapping |
| 0.2 | PostgreSQL and catalog ingestion |
| 0.3 | Local semantic models and vector search |
| 0.4 | Hybrid recommendation engine |
| 0.5 | Responsive discovery interface |
| 0.6 | Movie DNA |
| 0.7 | Adaptive personalization |
| 0.8 | Explainable recommendations |
| 0.9 | ML Lab and benchmarking |
| 1.0 | Production acceptance, deployment and public demo |

See [detailed release criteria](docs/ROADMAP.md). The branch contains the release candidate, not an assertion that all acceptance criteria have passed.

## Data and attribution

Historical movie metadata and ratings were inherited from the prototype. Original dataset versions, redistribution permissions and matching coverage must be verified before an external production launch. A current catalog requires an authorized import; the application does not claim live or complete coverage. Review the [MovieLens dataset terms](https://grouplens.org/datasets/movielens/) and any TMDB metadata/poster requirements before publishing.

---

<div align="center">

**MovieML** · Recommendation systems · Machine learning engineering

Developed by [Kalin Petrov](https://github.com/kalinpetrovbg).

</div>

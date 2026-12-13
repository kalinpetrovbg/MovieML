# MovieML roadmap

| Milestone | Implementation in release candidate | Release acceptance |
|---|---|---|
| 0.1 | New engine, explicit ID mapping, no dense N×N matrix | CI and source verification |
| 0.2 | SQLAlchemy persistence, PostgreSQL, paired dataset import | Import authorized current catalog and matched ratings |
| 0.3 | LSA, optional local transformer, pgvector exact retrieval | Test PostgreSQL and transformer in deployment |
| 0.4 | Weighted hybrid ranking and sparse matrix factorization | Measure and tune weights |
| 0.5 | Responsive discovery interface and optional poster URLs | Browser and accessibility review, authorized poster source |
| 0.6 | Movie DNA genre profile | User acceptance |
| 0.7 | Session feedback and adaptive latent/semantic profiles | Evaluate on behavioral data |
| 0.8 | Explainable per-signal contributions | Validate numerical consistency |
| 0.9 | Offline temporal evaluation and ML Lab | Produce real metrics on verified data |
| 1.0 | Docker, CI, versioned API and documentation | CI green, deployment, smoke test, security and data licensing review |

No public deployment, current catalog or benchmark numbers are claimed until validated. The baseline uses no external AI or LLM APIs.

"""MovieML web application and versioned API."""
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
from typing import Literal
from uuid import UUID
import joblib
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app.store import Store, ROOT
from app.engine import Engine, fingerprint

def create_app(store=None):
    @asynccontextmanager
    async def lifespan(app):
        db = store or Store()
        db.bootstrap()
        catalog, history = db.catalog(), db.history()
        transformer = os.getenv("TRANSFORMER_PATH")
        artifact = Path(os.getenv("MODEL_ARTIFACT", "artifacts/model.joblib"))
        # Only load locally generated, trusted artifacts.
        expected = fingerprint(catalog, history, transformer or "")
        if artifact.is_file():
            payload = joblib.load(artifact)
            if payload["fingerprint"] != expected:
                raise RuntimeError("Model is stale; run python -m app.train")
            engine = payload["engine"]
        else:
            if history:
                raise RuntimeError("Train mapped ratings offline: python -m app.train")
            engine = Engine(catalog, transformer_path=transformer)
        db.index(engine.ids, engine.embeddings)
        app.state.store, app.state.engine = db, engine
        app.state.evaluation = artifact.with_name("evaluation.json") if artifact.is_file() else None
        app.state.fingerprint = expected
        yield
        db.engine.dispose()

    app = FastAPI(title="MovieML", version="1.0.0-rc.1", lifespan=lifespan,
                  description="Local machine learning movie recommendation engine")
    app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")
    app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(ROOT / "web/index.html")

    @app.get("/health")
    def health(request: Request):
        return {"status": "ok", "movies": len(request.app.state.engine.ids)}

    @app.get("/api/v1/info")
    def info(request: Request):
        e = request.app.state.engine
        return dict(movies=len(e.ids), ratings=len(e.history), model=e.mode,
                    collaborative=e.item_factors is not None,
                    genres=sorted({g for m in e.catalog for g in m.get("genres", [])}),
                    vector_backend="pgvector" if request.app.state.store.pg else "NumPy")

    @app.get("/api/v1/movies")
    def movies(request: Request, q: str = Query("", max_length=150), limit: int = Query(20, ge=1, le=50)):
        e = request.app.state.engine
        return [m for m in e.catalog if q.casefold() in m["title"].casefold()][:limit]

    @app.get("/api/v1/movies/{movie_id}")
    def movie(request: Request, movie_id: int):
        e = request.app.state.engine
        if movie_id not in e.lookup:
            raise HTTPException(404, "Movie not found")
        return e.catalog[e.lookup[movie_id]]

    @app.get("/api/v1/recommend")
    def recommend(request: Request, q: str = Query("", max_length=500), seed: int | None = None,
                  session_id: UUID | None = None, genre: str = Query("", max_length=80),
                  max_runtime: int | None = Query(None, ge=1, le=600),
                  min_year: int | None = Query(None, ge=1870, le=2100),
                  max_year: int | None = Query(None, ge=1870, le=2100),
                  limit: int = Query(12, ge=1, le=50),
                  method: Literal["hybrid", "popularity", "semantic", "content", "collaborative"] = "hybrid"):
        e, db = request.app.state.engine, request.app.state.store
        if seed is not None and seed not in e.lookup:
            raise HTTPException(404, "Movie not found")
        if min_year and max_year and min_year > max_year:
            raise HTTPException(422, "Invalid year range")
        prefs = db.preferences(str(session_id)) if session_id else {}
        candidates = None
        # Exact vector search through pgvector for unfiltered standalone semantic queries.
        if method == "semantic" and q and not (prefs or seed or genre or max_runtime or min_year or max_year):
            vector = e.query_vector(q)
            candidates = db.nearest(vector, limit)
        return e.rank(query=q, seed=seed, prefs=prefs, genre=genre, max_runtime=max_runtime,
                      min_year=min_year, max_year=max_year, limit=limit, method=method,
                      candidates=candidates)

    class Rating(BaseModel):
        session_id: UUID
        movie_id: int
        value: Literal[-1, 0, 1]

    @app.post("/api/v1/feedback")
    def feedback(request: Request, rating: Rating):
        e, db = request.app.state.engine, request.app.state.store
        if rating.movie_id not in e.lookup:
            raise HTTPException(404, "Movie not found")
        db.rate(str(rating.session_id), rating.movie_id, rating.value)
        return e.profile(db.preferences(str(rating.session_id)))

    @app.get("/api/v1/profile/{session_id}")
    def profile(request: Request, session_id: UUID):
        return request.app.state.engine.profile(request.app.state.store.preferences(str(session_id)))

    @app.get("/api/v1/lab")
    def lab(request: Request):
        p = request.app.state.evaluation
        if p is None or not p.is_file():
            return {"status": "unavailable", "reason": "Run offline training with paired MovieLens ratings and links"}
        report = json.loads(p.read_text())
        if report.get("fingerprint") != request.app.state.fingerprint:
            return {"status": "unavailable", "reason": "Evaluation report is stale; retrain the model"}
        return report

    return app

app = create_app()

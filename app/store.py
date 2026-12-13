"""Persistent catalog, mapped ratings, anonymous feedback and vector index."""
import json
import os
from pathlib import Path
import pandas as pd
from sqlalchemy import (create_engine, MetaData, Table, Column, Integer, String,
                        Float, JSON, Text, select, delete, text, BigInteger)
from pgvector.sqlalchemy import Vector

DIM = 384
ROOT = Path(__file__).resolve().parents[1]
metadata = MetaData()
movies = Table("movies", metadata, Column("id", Integer, primary_key=True),
               Column("title", Text, nullable=False), Column("payload", JSON, nullable=False))
ratings = Table("ratings", metadata, Column("user_id", Integer, primary_key=True),
                Column("movie_id", Integer, primary_key=True), Column("rating", Float),
                Column("timestamp", BigInteger))
feedback = Table("feedback", metadata, Column("session_id", String(36), primary_key=True),
                 Column("movie_id", Integer, primary_key=True), Column("value", Float))
vectors = Table("movie_vectors", metadata, Column("movie_id", Integer, primary_key=True),
                Column("embedding", Vector(DIM).with_variant(JSON(), "sqlite")))

def names(value):
    try:
        return [x["name"] for x in json.loads(value)]
    except (ValueError, TypeError, KeyError):
        return []

def catalog_from_csv(path, credits_path=None):
    data = pd.read_csv(path).fillna("")
    credits = {}
    if credits_path and Path(credits_path).exists():
        for row in pd.read_csv(credits_path).fillna("").to_dict("records"):
            try:
                crew = json.loads(row["crew"])
                directors = [x["name"] for x in crew if x.get("job") == "Director"]
            except (ValueError, TypeError, KeyError):
                directors = []
            credits[int(row["movie_id"])] = (names(row["cast"])[:5], directors)
    result = []
    for row in data.to_dict("records"):
        mid = int(row["id"])
        cast, directors = credits.get(mid, ([], []))
        result.append(dict(id=mid, title=str(row["title"]), overview=str(row.get("overview", "")),
                           genres=names(row.get("genres")), keywords=names(row.get("keywords")),
                           cast=cast, directors=directors, release_date=str(row.get("release_date", "")),
                           runtime=int(float(row.get("runtime") or 0)),
                           vote_average=float(row.get("vote_average") or 0),
                           vote_count=int(float(row.get("vote_count") or 0)),
                           poster_path=str(row.get("poster_path", "")),
                           language=str(row.get("original_language", ""))))
    return result

def mapped_ratings(ratings_path, links_path, valid_ids):
    """Only join using an explicit MovieLens -> TMDB mapping, never raw ID equality."""
    links = pd.read_csv(links_path, usecols=["movieId", "tmdbId"]).dropna()
    if links.movieId.duplicated().any():
        raise ValueError("Duplicate MovieLens IDs in links.csv")
    raw = pd.read_csv(ratings_path, usecols=["userId", "movieId", "rating", "timestamp"])
    joined = raw.merge(links, on="movieId", validate="many_to_one")
    joined = joined[joined.tmdbId.isin(valid_ids) & joined.rating.between(.5, 5)]
    joined = joined.sort_values("timestamp").drop_duplicates(["userId", "tmdbId"], keep="last")
    return [dict(user_id=int(u), movie_id=int(m), rating=float(r), timestamp=int(t))
            for u, m, r, t in joined[["userId", "tmdbId", "rating", "timestamp"]].itertuples(index=False, name=None)]

class Store:
    def __init__(self, url=None):
        url = url or os.getenv("DATABASE_URL", "sqlite:///movie_ml.db")
        self.engine = create_engine(url)
        self.pg = self.engine.dialect.name == "postgresql"
        with self.engine.begin() as conn:
            if self.pg:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            metadata.create_all(conn)

    def catalog(self):
        with self.engine.connect() as conn:
            return [r.payload for r in conn.execute(select(movies).order_by(movies.c.id))]

    def bootstrap(self):
        if not self.catalog():
            self.replace_catalog(catalog_from_csv(ROOT / "data/movies.csv", ROOT / "data/credits.csv"))

    def replace_catalog(self, rows):
        with self.engine.begin() as conn:
            conn.execute(delete(vectors))
            conn.execute(delete(movies))
            if rows:
                conn.execute(movies.insert(), [dict(id=m["id"], title=m["title"], payload=m) for m in rows])

    def history(self):
        with self.engine.connect() as conn:
            return [dict(r._mapping) for r in conn.execute(select(ratings))]

    def replace_ratings(self, rows):
        with self.engine.begin() as conn:
            conn.execute(delete(ratings))
            if rows:
                conn.execute(ratings.insert(), rows)

    def preferences(self, session_id):
        with self.engine.connect() as conn:
            return {r.movie_id: r.value for r in conn.execute(
                select(feedback).where(feedback.c.session_id == session_id))}

    def rate(self, session_id, movie_id, value):
        # SQLite and PostgreSQL have native atomic upsert.
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        stmt = (pg_insert if self.pg else sqlite_insert)(feedback).values(
            session_id=session_id, movie_id=movie_id, value=value)
        stmt = stmt.on_conflict_do_update(index_elements=["session_id", "movie_id"],
                                          set_={"value": value})
        with self.engine.begin() as conn:
            conn.execute(stmt)

    def index(self, ids, matrix):
        with self.engine.begin() as conn:
            conn.execute(delete(vectors))
            if ids:
                conn.execute(vectors.insert(), [dict(movie_id=int(i), embedding=v.tolist())
                                                for i, v in zip(ids, matrix)])

    def nearest(self, vector, limit):
        if not self.pg or not any(vector):
            return None
        with self.engine.connect() as conn:
            distance = vectors.c.embedding.cosine_distance(vector.tolist())
            return [r.movie_id for r in conn.execute(select(vectors.c.movie_id)
                    .order_by(distance, vectors.c.movie_id).limit(limit))]

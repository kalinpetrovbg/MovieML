"""Local semantic retrieval, matrix factorization and explainable hybrid ranking."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from app.store import DIM

WEIGHTS = {"semantic": .45, "content": .15, "collaborative": .25, "popularity": .15}

def document(m):
    return " ".join([m["title"], m.get("overview", ""), *m.get("genres", []),
                     *m.get("keywords", []), *m.get("cast", []), *m.get("directors", [])])

def fingerprint(catalog, history, model_name=""):
    raw = json.dumps([catalog, sorted(history, key=lambda x: (x["user_id"], x["movie_id"])), model_name],
                     sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()

def unit(v):
    n = np.linalg.norm(v)
    return v / n if n else v

class Engine:
    def __init__(self, catalog, history=(), transformer_path=None):
        self.catalog = catalog
        self.ids = [m["id"] for m in catalog]
        self.lookup = {m: i for i, m in enumerate(self.ids)}
        if not self.ids:
            raise ValueError("Catalog is empty")
        self.history = [r for r in history if r["movie_id"] in self.lookup]
        docs = [document(m) for m in catalog]
        self.tfidf = TfidfVectorizer(stop_words="english", max_features=40000, ngram_range=(1, 2))
        self.terms = self.tfidf.fit_transform(docs)
        self.transformer_path = transformer_path
        self._transformer = None
        self.svd = None
        if transformer_path:
            dense = self.transformer().encode(docs, normalize_embeddings=True, show_progress_bar=False)
            self.mode = "local sentence transformer"
        else:
            components = min(128, self.terms.shape[0] - 1, self.terms.shape[1] - 1)
            if components >= 2:
                self.svd = TruncatedSVD(n_components=components, random_state=42, n_iter=7)
                dense = self.svd.fit_transform(self.terms)
            else:
                dense = self.terms.toarray()
            self.mode = "TF-IDF + latent semantic analysis"
        self.embeddings = self.pad(dense)
        counts = np.asarray([m.get("vote_count", 0) for m in catalog], float)
        votes = np.asarray([m.get("vote_average", 0) for m in catalog], float)
        threshold = max(1., float(np.quantile(counts, .9)))
        self.popularity = np.clip((counts * votes + threshold * votes.mean()) /
                                  (counts + threshold) / 10, 0, 1)
        self.users = {}
        self.item_factors = None
        self.user_factors = None
        self.train_collaborative()

    def transformer(self):
        if self._transformer is None:
            from sentence_transformers import SentenceTransformer
            if not Path(self.transformer_path).is_dir():
                raise ValueError("TRANSFORMER_PATH must be a local model directory")
            self._transformer = SentenceTransformer(self.transformer_path, local_files_only=True)
        return self._transformer

    def __getstate__(self):
        state = self.__dict__.copy()
        state["_transformer"] = None
        return state

    @staticmethod
    def pad(dense):
        dense = np.asarray(dense, dtype=np.float32)
        if dense.shape[1] > DIM:
            raise ValueError(f"Embedding dimension must be <= {DIM}")
        return normalize(np.pad(dense, ((0, 0), (0, DIM - dense.shape[1])))).astype(np.float32)

    def query_vector(self, query):
        if self.transformer_path:
            dense = self.transformer().encode([query], normalize_embeddings=True)
        else:
            sparse = self.tfidf.transform([query])
            dense = self.svd.transform(sparse) if self.svd is not None else sparse.toarray()
        return self.pad(dense)[0]

    def train_collaborative(self):
        self.users = {u: i for i, u in enumerate(sorted({r["user_id"] for r in self.history}))}
        if len(self.users) < 2 or len(self.ids) < 2:
            return
        rows = [self.users[r["user_id"]] for r in self.history]
        cols = [self.lookup[r["movie_id"]] for r in self.history]
        vals = [r["rating"] - 3. for r in self.history]
        matrix = csr_matrix((vals, (rows, cols)), shape=(len(self.users), len(self.ids)))
        if not matrix.nnz or not np.any(matrix.data):
            return
        k = min(32, min(matrix.shape) - 1)
        u, s, vt = svds(matrix, k=k, random_state=42)
        self.user_factors = u * np.sqrt(s)
        self.item_factors = vt.T * np.sqrt(s)

    def profile_vector(self, prefs):
        entries = [(self.lookup[mid], v) for mid, v in prefs.items() if mid in self.lookup and v]
        if not entries:
            return np.zeros(DIM, dtype=np.float32)
        return unit(sum(self.embeddings[i] * v for i, v in entries))

    def profile(self, prefs):
        genres = {}
        for mid, val in prefs.items():
            if mid in self.lookup:
                for genre in self.catalog[self.lookup[mid]].get("genres", []):
                    genres[genre] = genres.get(genre, 0.) + val
        return dict(rated=len(prefs), genres=[{"genre": g, "affinity": round(v, 2)}
                    for g, v in sorted(genres.items(), key=lambda p: -p[1]) if v > 0])

    def rank(self, *, query="", seed=None, prefs=None, user_id=None, genre="", max_runtime=None,
             min_year=None, max_year=None, limit=12, method="hybrid", candidates=None):
        prefs = prefs or {}
        signals = {"popularity": self.popularity}
        q = self.query_vector(query) if query else np.zeros(DIM)
        if seed in self.lookup:
            q = unit(q + self.embeddings[self.lookup[seed]])
        p = self.profile_vector(prefs)
        q = unit(q + p)
        if np.any(q):
            signals["semantic"] = np.clip(self.embeddings @ q, 0, 1)
        if seed in self.lookup:
            signals["content"] = np.asarray((self.terms @ self.terms[self.lookup[seed]].T).toarray()).ravel()
        elif query:
            signals["content"] = np.asarray((self.terms @ self.tfidf.transform([query]).T).toarray()).ravel()
        if self.item_factors is not None:
            latent = None
            if user_id in self.users:
                latent = self.user_factors[self.users[user_id]]
            elif prefs:
                pairs = [(self.item_factors[self.lookup[mid]], v) for mid, v in prefs.items()
                         if mid in self.lookup and v]
                if pairs:
                    x = np.asarray([a for a, _ in pairs])
                    y = np.asarray([v * 2 for _, v in pairs])
                    latent = np.linalg.solve(x.T @ x + .5 * np.eye(x.shape[1]), x.T @ y)
            if latent is not None:
                signals["collaborative"] = np.clip((3 + self.item_factors @ latent) / 5, 0, 1)
        weights = {k: WEIGHTS[k] for k in signals}
        if method != "hybrid":
            if method not in signals:
                return []
            weights = {method: 1.}
        denom = sum(weights.values())
        weights = {k: v / denom for k, v in weights.items()}
        scores = sum(signals[k] * v for k, v in weights.items())
        excluded = set(prefs)
        if seed is not None:
            excluded.add(seed)
        if user_id is not None:
            excluded.update(r["movie_id"] for r in self.history if r["user_id"] == user_id)
        allowed = set(candidates) if candidates is not None else None
        out = []
        for i in np.argsort(-scores, kind="stable"):
            m = self.catalog[i]
            if m["id"] in excluded or (allowed is not None and m["id"] not in allowed):
                continue
            if genre and genre not in m.get("genres", []):
                continue
            if max_runtime and (not m.get("runtime") or m["runtime"] > max_runtime):
                continue
            year = int(m["release_date"][:4]) if m.get("release_date", "")[:4].isdigit() else 0
            if min_year and year < min_year or max_year and (not year or year > max_year):
                continue
            out.append({**m, "score": round(float(scores[i]), 4),
                        "signals": {k: {"value": round(float(signals[k][i]), 4),
                                        "weight": round(w, 4),
                                        "contribution": round(float(signals[k][i] * w), 4)}
                                    for k, w in weights.items()}})
            if len(out) >= limit:
                break
        return out

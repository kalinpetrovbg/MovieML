"""Time-aware per-user holdout; no held-out rating is used for model fitting."""
import math
import time
import numpy as np
from app.engine import Engine

def evaluate(catalog, history, k=10, max_users=100, transformer_path=None):
    valid_ids = {m["id"] for m in catalog}
    history = [r for r in history if r["movie_id"] in valid_ids]
    grouped = {}
    for row in history:
        grouped.setdefault(row["user_id"], []).append(row)
    train, test, held_ratings = [], {}, {}
    for uid, rows in sorted(grouped.items()):
        rows.sort(key=lambda r: (r["timestamp"], r["movie_id"]))
        if len(rows) >= 5 and len(test) < max_users:
            split = max(1, int(len(rows) * .8))
            held = {r["movie_id"] for r in rows[split:] if r["rating"] >= 4}
            if held:
                train.extend(rows[:split])
                test[uid] = held
                held_ratings[uid] = rows[split:]
                continue
        train.extend(rows)
    if not test:
        return {"status": "unavailable", "reason": "Not enough explicitly mapped ratings for temporal holdout"}
    start = time.perf_counter()
    engine = Engine(catalog, train, transformer_path)
    training_ms = round((time.perf_counter() - start) * 1000, 2)
    profiles = {u: {} for u in test}
    for r in train:
        if r["user_id"] in profiles:
            profiles[r["user_id"]][r["movie_id"]] = (r["rating"] - 3) / 2
    errors = []
    if engine.item_factors is not None:
        for uid, rows in held_ratings.items():
            if uid in engine.users:
                scores = np.clip(3 + engine.item_factors @ engine.user_factors[engine.users[uid]], .5, 5)
                errors.extend((float(scores[engine.lookup[r["movie_id"]]]) - r["rating"]) ** 2 for r in rows)
    results = []
    for method in ["popularity", "semantic", "collaborative", "hybrid"]:
        if method == "collaborative" and engine.item_factors is None:
            continue
        precision, recall, ndcg, latency, diversity = [], [], [], [], []
        exposed = set()
        for uid, relevant in test.items():
            start = time.perf_counter()
            ranked = engine.rank(prefs=profiles[uid], user_id=uid, limit=k, method=method)
            latency.append((time.perf_counter() - start) * 1000)
            ids = [r["id"] for r in ranked]
            exposed.update(ids)
            if len(ids) > 1:
                v = engine.embeddings[[engine.lookup[mid] for mid in ids]]
                pairs = (v @ v.T)[np.triu_indices(len(ids), 1)]
                diversity.append(float(np.mean(1 - np.clip(pairs, -1, 1))))
            hits = [int(mid in relevant) for mid in ids]
            precision.append(sum(hits) / k)
            recall.append(sum(hits) / len(relevant))
            ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
            ndcg.append(sum(hit / math.log2(i + 2) for i, hit in enumerate(hits)) / ideal)
        results.append(dict(method=method, precision_at_k=float(np.mean(precision)),
                            recall_at_k=float(np.mean(recall)), ndcg_at_k=float(np.mean(ndcg)),
                            coverage=len(exposed) / len(catalog), diversity=float(np.mean(diversity)) if diversity else None,
                            rmse=math.sqrt(float(np.mean(errors))) if method == "collaborative" and errors else None,
                            p95_ms=float(np.percentile(latency, 95))))
    return dict(status="complete", protocol="per-user chronological 80/20 holdout; relevance >= 4",
                k=k, users=len(test), train_ratings=len(train), training_ms=training_ms, results=results)

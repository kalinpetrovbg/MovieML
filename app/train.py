"""Import paired MovieLens ratings/links, build an offline model and evaluate."""
import argparse
import json
import os
from pathlib import Path
import joblib
from app.store import Store, mapped_ratings, catalog_from_csv, ROOT
from app.engine import Engine, fingerprint
from app.evaluation import evaluate

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ratings", type=Path)
    parser.add_argument("--links", type=Path)
    parser.add_argument("--movies", type=Path)
    parser.add_argument("--credits", type=Path)
    parser.add_argument("--artifact", type=Path, default=Path("artifacts/model.joblib"))
    args = parser.parse_args()
    if bool(args.ratings) != bool(args.links):
        parser.error("--ratings and --links must be supplied together from the same MovieLens release")
    store = Store()
    if args.movies:
        store.replace_catalog(catalog_from_csv(args.movies, args.credits))
    else:
        store.bootstrap()
    catalog = store.catalog()
    if args.ratings:
        rows = mapped_ratings(args.ratings, args.links, {m["id"] for m in catalog})
        if not rows:
            parser.error("No valid mapped ratings; check data sources")
        store.replace_ratings(rows)
        print(f"Imported {len(rows)} mapped ratings")
    history = store.history()
    transformer = os.getenv("TRANSFORMER_PATH")
    engine = Engine(catalog, history, transformer)
    args.artifact.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"fingerprint": fingerprint(catalog, history, transformer or ""), "engine": engine}, args.artifact)
    store.index(engine.ids, engine.embeddings)
    report = evaluate(catalog, history, transformer_path=transformer)
    report["fingerprint"] = fingerprint(catalog, history, transformer or "")
    args.artifact.with_name("evaluation.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()

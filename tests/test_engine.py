import numpy as np
import pytest
from app.engine import Engine
from app.store import Store, mapped_ratings
from app.evaluation import evaluate

@pytest.fixture
def catalog():
    return [dict(id=i, title=t, overview=d, genres=[g], keywords=[], cast=[], directors=[],
                 release_date="2014-01-01", runtime=100+i, vote_count=100+i, vote_average=8)
            for i,t,d,g in [(1,"Space","spaceship galaxy astronaut","Sci-Fi"),
                            (2,"Orbit","astronaut galaxy spaceship","Sci-Fi"),
                            (3,"Romance","love wedding romance","Drama"),
                            (4,"Moon","moon space astronaut","Sci-Fi"),
                            (5,"Crime","detective police crime","Crime"),
                            (6,"Ocean","sea ship adventure","Adventure")]]

def test_semantic_and_explanations(catalog):
    e=Engine(catalog)
    ranked=e.rank(seed=1, genre="Sci-Fi", limit=2)
    assert ranked[0]["id"]==2
    assert {r["id"] for r in ranked}=={2,4}
    for r in ranked:
        assert abs(r["score"]-sum(s["contribution"] for s in r["signals"].values()))<.001

def test_adaptive_feedback(catalog):
    e=Engine(catalog)
    ranked=e.rank(prefs={1:1,3:-1}, limit=4)
    assert not {1,3}.intersection(r["id"] for r in ranked)
    assert e.profile({1:1,3:-1})["genres"][0]["genre"]=="Sci-Fi"

def test_mapping(tmp_path):
    r=tmp_path/"ratings.csv";r.write_text("userId,movieId,rating,timestamp\n1,31,4,10\n1,2,5,11\n")
    l=tmp_path/"links.csv";l.write_text("movieId,tmdbId\n31,2\n2,99\n")
    assert mapped_ratings(r,l,{2})==[dict(user_id=1,movie_id=2,rating=4.,timestamp=10)]

def test_store_and_feedback(tmp_path,catalog):
    store=Store("sqlite:///"+str(tmp_path/"test.db"))
    store.replace_catalog(catalog)
    assert len(store.catalog())==6
    store.rate("one",1,1)
    store.rate("one",1,-1)
    assert store.preferences("one")=={1:-1}
    assert store.preferences("two")=={}

def test_collaborative_and_evaluation(catalog):
    history=[dict(user_id=u,movie_id=i,rating=4.5 if i%2 else 4.,timestamp=i)
             for u in range(1,4) for i in range(1,7)]
    e=Engine(catalog,history)
    assert e.item_factors is not None
    r=e.rank(prefs={1:1},method="collaborative",limit=3)
    assert len(r)==3 and "collaborative" in r[0]["signals"]
    p=evaluate(catalog,history,k=2)
    assert p["status"]=="complete"
    assert all(0<=x["ndcg_at_k"]<=1 for x in p["results"])

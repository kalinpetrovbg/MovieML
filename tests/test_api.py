from fastapi.testclient import TestClient
from app.main import create_app
from app.store import Store
from uuid import uuid4

def test_api(tmp_path,monkeypatch):
    monkeypatch.setenv("MODEL_ARTIFACT",str(tmp_path/"missing.joblib"))
    monkeypatch.delenv("TRANSFORMER_PATH",raising=False)
    db=Store("sqlite:///"+str(tmp_path/"api.db"))
    db.replace_catalog([dict(id=i,title=t,overview=t,genres=["Sci-Fi"],keywords=[],cast=[],directors=[],
                           release_date="2014-01-01",runtime=90,vote_average=7,vote_count=100)
                        for i,t in [(1,"Galaxy space"),(2,"Galaxy astronaut"),(3,"Ocean ship")]])
    with TestClient(create_app(db)) as c:
        assert c.get("/").status_code==200
        assert c.get("/health").json()["movies"]==3
        assert c.get("/api/v1/recommend?limit=0").status_code==422
        assert c.get("/api/v1/recommend?seed=99").status_code==404
        assert len(c.get("/api/v1/recommend?seed=1").json())==2
        session=str(uuid4())
        assert c.post("/api/v1/feedback",json={"session_id":session,"movie_id":1,"value":1}).status_code==200
        assert c.get("/api/v1/profile/"+session).json()["rated"]==1
        assert all(m["id"]!=1 for m in c.get("/api/v1/recommend",params={"session_id":session}).json())
        assert c.get("/api/v1/lab").json()["status"]=="unavailable"

import os
import pytest
import numpy as np
from app.store import Store, DIM

@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL test database not configured")
def test_pgvector_roundtrip():
    db = Store(os.environ["TEST_DATABASE_URL"])
    db.replace_catalog([{"id": 1001, "title": "A"}, {"id": 1002, "title": "B"}])
    vectors = np.zeros((2, DIM), dtype=np.float32)
    vectors[0, 0] = 1
    vectors[1, 1] = 1
    db.index([1001,1002], vectors)
    assert db.nearest(vectors[0],1)==[1001]
    db.rate("test-session",1001,1)
    assert db.preferences("test-session")=={1001:1}

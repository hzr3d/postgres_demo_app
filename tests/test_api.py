import os
import uuid
import requests as r
from decimal import Decimal

BASE_URL = os.getenv("BASE_URL", "http://api:8000")
def url(p): return f"{BASE_URL}{p}"

def test_health():
    res = r.get(url("/health"))
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

def test_crud_and_ops():
    email_a = f"alice-{uuid.uuid4().hex[:8]}@example.com"
    email_b = f"bob-{uuid.uuid4().hex[:8]}@example.com"

    a = r.post(url("/users"), json={
        "name": "Alice", "email": email_a, "balance": 100, "meta": {"role": "admin"}
    }); assert a.status_code == 200
    a = a.json(); aid = a["id"]

    b = r.post(url("/users"), json={
        "name": "Bob", "email": email_b, "balance": 25, "meta": {"role": "user"}
    }); assert b.status_code == 200
    b = b.json(); bid = b["id"]

    L = r.get(url("/users")); assert L.status_code == 200 and isinstance(L.json(), list)

    g = r.get(url(f"/users/{aid}")); assert g.status_code == 200 and g.json()["email"] == email_a

    p = r.patch(url(f"/users/{aid}"), json={"balance": 120, "meta": {"role": "admin", "dept": "R&D"}})
    assert p.status_code == 200 and Decimal(p.json()["balance"]) == Decimal(120)

    u = r.put(url("/users/upsert"), json={
        "name": "Alice A.", "email": email_a, "balance": 150, "meta": {"role": "admin", "dept": "R&D"}
    })
    assert u.status_code == 200 and Decimal(u.json()["balance"]) == Decimal(150)

    t = r.post(url("/transfer"), json={"from_id": aid, "to_id": bid, "amount": 20})
    assert t.status_code == 200

    f = r.get(url("/users/by_meta"), params={"key": "role", "value": "admin"})
    assert f.status_code == 200 and any(u["email"] == email_a for u in f.json())

    tot = r.get(url("/stats/total_balance")); assert tot.status_code == 200
    assert "total_balance" in tot.json()

    d = r.delete(url(f"/users/{bid}")); assert d.status_code == 200 and d.json()["deleted"] == bid


import pandas as pd
import pytest

from fxgold import collector
from fxgold.api import create_app
from fxgold.db import Database
from test_all import FRANK, YAHOO


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(collector, "fetch_fx", lambda s, e: collector.parse_frankfurter(FRANK))
    monkeypatch.setattr(collector, "fetch_gold", lambda s, e: collector.parse_yahoo(YAHOO))
    return create_app(Database(":memory:")).test_client()


@pytest.fixture
def loaded(client):
    assert client.post("/api/sync", json={"years": 1}).status_code == 200
    return client


def test_health_and_assets(client):
    assert client.get("/api/health").json["records"] == 0
    assert len(client.get("/api/assets").json) == 11


def test_sync_then_queries(loaded):
    j = loaded.get("/api/prices?codes=USD&limit=2").json
    assert j["total"] == 3 and len(j["items"]) == 2
    assert j["items"][0]["date"] == "2024-01-05"
    s = loaded.get("/api/series?codes=USD,EUR").json
    assert len(s["dates"]) == 4 and s["series"]["USD"][2] == 24500.0   # 04/01 dien tu 03/01
    r = loaded.get("/api/series?codes=USD&rebase=1").json
    assert r["series"]["USD"][0] == 100
    assert loaded.get("/api/latest").json[0]["date"]


def test_crud_flow(client):
    r = client.post("/api/prices", json={"asset_code": "USD", "date": "2024-02-01", "value": 24000, "note": "x"})
    assert r.status_code == 201
    pid = r.json["id"]
    assert client.post("/api/prices", json={"asset_code": "USD", "date": "2024-02-01", "value": 1}).status_code == 400
    assert client.post("/api/prices", json={"asset_code": "USD"}).status_code == 400
    assert client.patch(f"/api/prices/{pid}", json={"value": 24100}).json["value"] == 24100
    assert client.get(f"/api/prices/{pid}").status_code == 200
    assert client.delete(f"/api/prices/{pid}").status_code == 204
    assert client.get(f"/api/prices/{pid}").status_code == 404
    assert client.delete(f"/api/prices/{pid}").status_code == 404


def test_stats(loaded):
    assert loaded.get("/api/stats/period-change?codes=USD,XAU_VND").json[0]["Ma"] in ("USD", "XAU_VND")
    assert loaded.get("/api/stats/change-by-period?codes=USD&freq=month").status_code == 200
    assert loaded.get("/api/stats/change-by-period?codes=USD&freq=bad").status_code == 400
    assert "USD" in loaded.get("/api/stats/volatility?codes=USD,EUR").json
    assert loaded.get("/api/stats/correlation?codes=USD,EUR").json["USD"]["USD"] == 1.0
    assert "MA7" in loaded.get("/api/stats/moving-average?codes=USD").json["USD"]
    assert loaded.get("/api/stats/period-change").status_code == 400      # thieu codes


def test_import_json_and_csv(client):
    rows = [{"asset_code": "USD", "date": "2024-03-01", "value": 24000}]
    assert client.post("/api/import", json={"rows": rows}).json["imported"] == 1
    from io import BytesIO
    f = BytesIO(b"asset_code,date,value\nEUR,2024-03-01,26000\n")
    assert client.post("/api/import", data={"file": (f, "a.csv")}).json["imported"] == 1


def test_sync_offline_gives_502(monkeypatch):
    def boom(*a, **k): raise collector.CollectorError("offline")
    monkeypatch.setattr(collector, "fetch_fx", boom); monkeypatch.setattr(collector, "fetch_gold", boom)
    c = create_app(Database(":memory:")).test_client()
    assert c.post("/api/sync").status_code == 502


def test_cors(client):
    assert client.options("/api/prices").headers["Access-Control-Allow-Origin"] == "*"


def test_export_csv_roundtrip(loaded):
    r = loaded.get("/api/export.csv?codes=USD")
    assert r.status_code == 200 and "text/csv" in r.content_type
    text = r.data.decode("utf-8-sig")
    assert text.splitlines()[0] == "asset_code,date,value,unit,source"
    assert len(text.splitlines()) == 4              # header + 3 ngay
    # CSV xuat ra nhap lai duoc bang /api/import
    c2 = create_app(Database(":memory:")).test_client()
    from io import BytesIO
    assert c2.post("/api/import", data={"file": (BytesIO(text.encode()), "x.csv")}).json["imported"] == 3

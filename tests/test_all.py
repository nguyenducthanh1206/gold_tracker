import pandas as pd
import pytest

from fxgold import analysis, collector, processing, service
from fxgold.db import Database

FRANK = {"rates": {
    "2024-01-02": {"VND": 24400.0, "EUR": 0.90, "JPY": 140.0},
    "2024-01-03": {"VND": 24500.0, "EUR": 0.92, "JPY": 142.0},
    "2024-01-05": {"VND": 24600.0, "EUR": 0.93, "JPY": 141.0}}}
YAHOO = {"chart": {"result": [{"timestamp": [1704153600, 1704240000, 1704412800],
         "indicators": {"quote": [{"close": [2060.0, 2070.0, 2050.0]}]}}]}}


@pytest.fixture
def db():
    d = Database(":memory:"); yield d; d.close()


def test_parse_and_convert_fx():
    long = processing.fx_to_vnd(collector.parse_frankfurter(FRANK))
    eur = long[(long.asset_code == "EUR") & (long.date == "2024-01-02")].value.iloc[0]
    assert eur == pytest.approx(24400 / 0.90)
    usd = long[long.asset_code == "USD"].value.tolist()
    assert usd == [24400.0, 24500.0, 24600.0]


def test_bad_payloads():
    with pytest.raises(collector.CollectorError):
        collector.parse_frankfurter({})
    with pytest.raises(collector.CollectorError):
        collector.parse_yahoo({"chart": {"result": None}})


def test_gold_conversion():
    long = processing.fx_to_vnd(collector.parse_frankfurter(FRANK))
    usd = long[long.asset_code == "USD"].set_index("date")["value"]
    g = processing.gold_to_vnd(collector.parse_yahoo(YAHOO), usd)
    v = g[(g.asset_code == "XAU_VND") & (g.date == "2024-01-02")].value.iloc[0]
    assert v == pytest.approx(2060 * 24400 * 37.5 / 31.1034768, rel=1e-6)


def test_clean_series_removes_bad():
    s = pd.Series([100, 101, None, -5, 100, 102, 99, 100000],
                  index=pd.date_range("2024-01-01", periods=8))
    c = processing.clean_series(s)
    assert (c > 0).all() and c.max() < 1000 and len(c) == 5


def test_fill_calendar_days():
    w = pd.DataFrame({"A": [1.0, 3.0]}, index=pd.to_datetime(["2024-01-01", "2024-01-04"]))
    f = processing.fill_calendar_days(w)
    assert len(f) == 4 and f["A"].tolist() == [1, 1, 1, 3]


def test_crud(db):
    db.add_price("USD", "2024-01-02", 24400)
    with pytest.raises(ValueError):
        db.add_price("USD", "2024-01-02", 1)          # trung khoa
    with pytest.raises(ValueError):
        db.add_price("USD", "2024-01-03", -1)         # vi pham CHECK
    with pytest.raises(ValueError):
        db.add_price("ZZZ", "2024-01-03", 1)          # khoa ngoai
    pid = db.query(["USD"]).id.iloc[0]
    assert db.update_price(pid, value=24500, note="sua") is True
    assert db.get(pid)["value"] == 24500
    assert db.delete_price(pid) is True and db.count() == 0
    assert db.delete_price(pid) is False


def test_search_filters_and_upsert(db):
    long = processing.fx_to_vnd(collector.parse_frankfurter(FRANK))
    assert db.upsert_prices(long, "frankfurter") == len(long)
    db.upsert_prices(long, "frankfurter")              # idempotent
    assert db.count() == len(long)
    assert len(db.query(["EUR"])) == 3
    assert len(db.query(["USD"], start="2024-01-03")) == 2
    assert len(db.query(["USD"], min_value=24450)) == 2
    assert len(db.query(source="khong-co")) == 0


def test_import_csv(db):
    df = pd.DataFrame({"asset_code": ["USD", "USD", "XXX", "EUR"],
                       "date": ["2024-01-01", "2024-01-01", "2024-01-01", "bad"],
                       "value": [1, 24000, 5, 3]})
    assert service.import_csv(db, df) == 1
    assert db.query(["USD"]).value.iloc[0] == 24000
    with pytest.raises(ValueError):
        service.import_csv(db, pd.DataFrame({"a": [1]}))


def test_sync_reports_errors_when_offline(db, monkeypatch):
    def boom(*a, **k): raise collector.CollectorError("offline")
    monkeypatch.setattr(collector, "fetch_fx", boom)
    monkeypatch.setattr(collector, "fetch_gold", boom)
    r = service.sync_online(db, pd.Timestamp("2024-01-01").date(), pd.Timestamp("2024-01-05").date())
    assert len(r["errors"]) == 2 and r["fx"] == 0


def test_sync_success(db, monkeypatch):
    monkeypatch.setattr(collector, "fetch_fx", lambda s, e: collector.parse_frankfurter(FRANK))
    monkeypatch.setattr(collector, "fetch_gold", lambda s, e: collector.parse_yahoo(YAHOO))
    r = service.sync_online(db, pd.Timestamp("2024-01-01").date(), pd.Timestamp("2024-01-05").date())
    assert not r["errors"] and r["fx"] > 0 and r["gold"] > 0
    assert len(db.query(["XAU_VND"])) == 3


def test_analysis():
    idx = pd.date_range("2024-01-01", periods=60)
    import numpy as np
    wave = np.sin(np.arange(60) / 3) * 0.05
    w = pd.DataFrame({"A": np.linspace(100, 159, 60) * (1 + wave),
                      "B": np.linspace(160, 101, 60) * (1 - wave)}, index=idx)
    pc = analysis.period_change(w).set_index("Ma")
    assert pc.loc["A", "Thay doi (%)"] == pytest.approx((w["A"].iloc[-1] / w["A"].iloc[0] - 1) * 100)
    assert pc.loc["B", "Thay doi (%)"] < 0
    assert analysis.rebase(w).iloc[0].tolist() == [100, 100]
    assert analysis.correlation(w).loc["A", "B"] < 0
    m = analysis.change_by_period(w["A"], "ME")
    assert len(m) == 2
    assert not analysis.multi_horizon(w["A"]).empty


def test_fetch_fx_merges_ecb_cross_with_yahoo_vnd(monkeypatch):
    """ECB khong co VND: VND phai den tu Yahoo, va ECB khong duoc bi hoi VND."""
    calls = {}
    def fake(url, params=None, timeout=30):
        calls[url.split("/")[2]] = params
        if "frankfurter" in url:
            return {"rates": {"2024-01-02": {"EUR": 0.90}, "2024-01-03": {"EUR": 0.92}}}
        return {"chart": {"result": [{"timestamp": [1704153600, 1704240000, 1704326400],
                "indicators": {"quote": [{"close": [24400.0, 24500.0, 24550.0]}]}}]}}
    monkeypatch.setattr(collector, "_get_json", fake)
    raw = collector.fetch_fx(pd.Timestamp("2024-01-01").date(), pd.Timestamp("2024-01-05").date())
    assert "VND" not in calls["api.frankfurter.dev"]["symbols"]
    long = processing.fx_to_vnd(raw)
    eur = long[(long.asset_code == "EUR") & (long.date == "2024-01-03")].value.iloc[0]
    assert eur == pytest.approx(24500 / 0.92)
    # ngay 04/01 ECB chua co -> EUR duoc dien tu 03/01 thay vi mat
    assert len(long[long.asset_code == "USD"]) == 3


def test_sync_labels_source_correctly(db, monkeypatch):
    monkeypatch.setattr(collector, "fetch_fx", lambda s, e: collector.parse_frankfurter(FRANK))
    monkeypatch.setattr(collector, "fetch_gold", lambda s, e: collector.parse_yahoo(YAHOO))
    service.sync_online(db, pd.Timestamp("2024-01-01").date(), pd.Timestamp("2024-01-05").date())
    assert set(db.query(["USD"]).source) == {"yahoo"}
    assert set(db.query(["EUR"]).source) == {"frankfurter+yahoo"}

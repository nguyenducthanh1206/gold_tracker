"""REST API (Flask) de front end goi. Chay: python run_api.py"""
from __future__ import annotations

import math
import os
from datetime import date, timedelta
from io import StringIO

import pandas as pd
from flask import Flask, Response, jsonify, request

from . import analysis, processing, service
from .db import Database


def _clean(v):
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, (pd.Timestamp, date)):
        return v.strftime("%Y-%m-%d")
    if hasattr(v, "item"):
        return _clean(v.item())
    return v


def records(df: pd.DataFrame) -> list[dict]:
    return [{k: _clean(v) for k, v in row.items()} for row in df.to_dict("records")]


def err(msg: str, code: int = 400):
    return jsonify({"error": msg}), code


def _codes() -> list[str] | None:
    raw = request.args.get("codes") or request.args.get("code")
    return [c.strip() for c in raw.split(",") if c.strip()] if raw else None


def _wide(db: Database, fill: bool = True) -> pd.DataFrame:
    codes = _codes()
    if not codes:
        raise ValueError("Thieu tham so 'codes' (vd: codes=USD,EUR)")
    df = db.query(codes, request.args.get("start"), request.args.get("end"))
    return processing.to_wide(df, fill=fill) if not df.empty else pd.DataFrame()


def create_app(db: Database | None = None) -> Flask:
    app = Flask(__name__)
    app.json.ensure_ascii = False
    db = db or Database(os.environ.get("FXGOLD_DB", "data/fxgold.db"))
    app.config["DB"] = db

    @app.after_request
    def cors(resp):  # cho phep front end o domain/port khac goi API
        resp.headers["Access-Control-Allow-Origin"] = os.environ.get("CORS_ORIGIN", "*")
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,PATCH,DELETE,OPTIONS"
        return resp

    @app.errorhandler(ValueError)
    def bad(e):
        return err(str(e), 400)

    @app.errorhandler(404)
    def nf(e):
        return err("Khong tim thay", 404)

    @app.route("/api/<path:_>", methods=["OPTIONS"])
    def options(_):
        return "", 204

    # ----- meta -----
    @app.get("/api/health")
    def health():
        lo, hi = db.date_range()
        return jsonify(status="ok", records=db.count(), date_from=lo, date_to=hi)

    @app.get("/api/assets")
    def assets():
        return jsonify(records(db.assets()))

    @app.get("/api/latest")
    def latest():
        df = db.query(_codes(), limit=100000)
        if df.empty:
            return jsonify([])
        df = df.sort_values("date").groupby("asset_code").tail(2)
        out = []
        for code, g in df.groupby("asset_code"):
            g = g.sort_values("date"); last = g.iloc[-1]
            chg = (last.value / g.iloc[0].value - 1) * 100 if len(g) > 1 else None
            out.append({"asset_code": code, "name": last["name"], "unit": last["unit"],
                        "date": last["date"], "value": last["value"], "change_pct": chg})
        return jsonify(records(pd.DataFrame(out)))

    # ----- CRUD -----
    @app.get("/api/prices")
    def list_prices():
        a = request.args
        df = db.query(_codes(), a.get("start"), a.get("end"), a.get("source"),
                      a.get("min_value", type=float), a.get("max_value", type=float))
        total = len(df)
        limit = min(a.get("limit", 500, type=int), 5000)
        offset = a.get("offset", 0, type=int)
        return jsonify(total=total, limit=limit, offset=offset,
                       items=records(df.iloc[offset:offset + limit]))

    @app.get("/api/export.csv")
    def export_csv():
        """Tai CSV (UTF-8 co BOM, mo duoc bang Excel). Dung cung bo loc nhu /api/prices."""
        a = request.args
        df = db.query(_codes(), a.get("start"), a.get("end"), a.get("source"),
                      a.get("min_value", type=float), a.get("max_value", type=float))
        df = df.sort_values(["asset_code", "date"])
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
        body = df[["asset_code", "date", "value", "unit", "source"]].to_csv(index=False)
        return Response("\ufeff" + body, mimetype="text/csv; charset=utf-8",
                        headers={"Content-Disposition": "attachment; filename=fxgold_prices.csv"})

    @app.get("/api/prices/<int:pid>")
    def get_price(pid):
        rec = db.get(pid)
        return jsonify(rec) if rec else err("Khong tim thay ban ghi", 404)

    @app.post("/api/prices")
    def create_price():
        d = request.get_json(silent=True) or {}
        for k in ("asset_code", "date", "value"):
            if k not in d:
                return err(f"Thieu truong '{k}'")
        pd.Timestamp(d["date"])  # kiem tra dinh dang ngay
        db.add_price(d["asset_code"], pd.Timestamp(d["date"]).strftime("%Y-%m-%d"),
                     float(d["value"]), d.get("source", "manual"), d.get("note", ""))
        pid = db.query([d["asset_code"]], start=d["date"], end=d["date"]).id.iloc[0]
        return jsonify(db.get(int(pid))), 201

    @app.route("/api/prices/<int:pid>", methods=["PUT", "PATCH"])
    def update_price(pid):
        d = request.get_json(silent=True) or {}
        if not db.get(pid):
            return err("Khong tim thay ban ghi", 404)
        db.update_price(pid, d.get("value"), d.get("date"), d.get("note"))
        return jsonify(db.get(pid))

    @app.delete("/api/prices/<int:pid>")
    def delete_price(pid):
        return ("", 204) if db.delete_price(pid) else err("Khong tim thay ban ghi", 404)

    # ----- thu thap / nhap -----
    @app.post("/api/sync")
    def sync():
        d = request.get_json(silent=True) or {}
        years = int(d.get("years", 2))
        start = date.today() - timedelta(days=365 * years)
        rep = service.sync_online(db, start)
        return jsonify(rep), (200 if not rep["errors"] or rep["fx"] or rep["gold"] else 502)

    @app.post("/api/import")
    def import_rows():
        """JSON {rows:[{asset_code,date,value}]} hoac multipart file 'file' (CSV)."""
        if "file" in request.files:
            df = pd.read_csv(StringIO(request.files["file"].read().decode("utf-8-sig")))
        else:
            df = pd.DataFrame((request.get_json(silent=True) or {}).get("rows", []))
        return jsonify(imported=service.import_csv(db, df))

    # ----- chuoi thoi gian & thong ke -----
    @app.get("/api/series")
    def series():
        """Chuoi gia theo ngay (da dien cuoi tuan). ?codes=USD,EUR&start&end&rebase=1"""
        w = _wide(db)
        if w.empty:
            return jsonify(dates=[], series={})
        if request.args.get("rebase") in ("1", "true"):
            w = analysis.rebase(w)
        return jsonify(dates=[d.strftime("%Y-%m-%d") for d in w.index],
                       series={c: [_clean(float(v)) if pd.notna(v) else None for v in w[c]] for c in w})

    @app.get("/api/stats/period-change")
    def period_change():
        w = _wide(db)
        return jsonify([] if w.empty else records(analysis.period_change(w)))

    @app.get("/api/stats/multi-horizon")
    def multi_horizon():
        w = _wide(db)
        return jsonify({c: records(analysis.multi_horizon(w[c])) for c in w} if not w.empty else {})

    @app.get("/api/stats/change-by-period")
    def change_by_period():
        freq = {"month": "ME", "quarter": "QE", "year": "YE"}.get(request.args.get("freq", "month"))
        if not freq:
            raise ValueError("freq phai la month|quarter|year")
        w = _wide(db)
        return jsonify({c: records(analysis.change_by_period(w[c], freq)) for c in w} if not w.empty else {})

    @app.get("/api/stats/volatility")
    def volatility():
        w = _wide(db)
        return jsonify({} if w.empty else {k: _clean(float(v)) for k, v in analysis.volatility(w).items()})

    @app.get("/api/stats/correlation")
    def correlation():
        w = _wide(db)
        if w.empty:
            return jsonify({})
        c = analysis.correlation(w)
        return jsonify({r: {k: _clean(float(v)) for k, v in c.loc[r].items()} for r in c.index})

    @app.get("/api/stats/moving-average")
    def moving_average():
        w = _wide(db)
        wins = tuple(int(x) for x in request.args.get("windows", "7,30").split(","))
        out = {}
        for c in w:
            ma = analysis.moving_averages(w[c].dropna(), wins)
            out[c] = {"dates": [d.strftime("%Y-%m-%d") for d in ma.index],
                      **{col: [_clean(float(v)) for v in ma[col]] for col in ma}}
        return jsonify(out)

    return app

"""Lop truy cap CSDL SQLite: khoi tao, CRUD, tim kiem/loc."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema.sql"

# Danh muc tai san mac dinh. Ty gia luu theo dang "so VND cho 1 don vi ngoai te".
DEFAULT_ASSETS = [
    ("USD", "Do la My", "currency", "VND / 1 USD"),
    ("EUR", "Euro", "currency", "VND / 1 EUR"),
    ("JPY", "Yen Nhat", "currency", "VND / 1 JPY"),
    ("GBP", "Bang Anh", "currency", "VND / 1 GBP"),
    ("CNY", "Nhan dan te", "currency", "VND / 1 CNY"),
    ("KRW", "Won Han Quoc", "currency", "VND / 1 KRW"),
    ("AUD", "Do la Uc", "currency", "VND / 1 AUD"),
    ("SGD", "Do la Singapore", "currency", "VND / 1 SGD"),
    ("THB", "Baht Thai", "currency", "VND / 1 THB"),
    ("XAU_USD", "Vang the gioi", "gold", "USD / oz"),
    ("XAU_VND", "Vang quy doi", "gold", "VND / luong"),
]


class Database:
    def __init__(self, path: str | Path = "data/fxgold.db"):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.init_schema()

    # ---------- khoi tao ----------
    def init_schema(self) -> None:
        self.conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.conn.executemany(
            "INSERT OR IGNORE INTO assets(code,name,kind,unit) VALUES (?,?,?,?)",
            DEFAULT_ASSETS,
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---------- assets ----------
    def assets(self) -> pd.DataFrame:
        return pd.read_sql_query("SELECT * FROM assets ORDER BY kind, code", self.conn)

    # ---------- CREATE ----------
    def add_price(self, asset_code: str, date: str, value: float,
                  source: str = "manual", note: str = "") -> None:
        """Them moi; neu trung (asset, date) se bao loi ValueError."""
        try:
            with self.conn:
                self.conn.execute(
                    "INSERT INTO prices(asset_code,date,value,source,note) VALUES (?,?,?,?,?)",
                    (asset_code, str(date), float(value), source, note),
                )
        except sqlite3.IntegrityError as e:
            raise ValueError(f"Khong the them ({asset_code}, {date}): {e}") from e

    def upsert_prices(self, df: pd.DataFrame, source: str) -> int:
        """df cot: asset_code, date, value. Ghi de neu da co. Tra ve so dong ghi."""
        if df.empty:
            return 0
        rows = [
            (r.asset_code, pd.Timestamp(r.date).strftime("%Y-%m-%d"), float(r.value), source)
            for r in df.itertuples(index=False)
        ]
        with self.conn:
            self.conn.executemany(
                """INSERT INTO prices(asset_code,date,value,source) VALUES (?,?,?,?)
                   ON CONFLICT(asset_code,date) DO UPDATE SET
                     value=excluded.value, source=excluded.source""",
                rows,
            )
        return len(rows)

    # ---------- READ / SEARCH ----------
    def query(self, asset_codes: list[str] | None = None, start: str | None = None,
              end: str | None = None, source: str | None = None,
              min_value: float | None = None, max_value: float | None = None,
              limit: int | None = None) -> pd.DataFrame:
        sql = ("SELECT p.id, p.asset_code, a.name, a.unit, p.date, p.value, p.source, p.note "
               "FROM prices p JOIN assets a ON a.code = p.asset_code WHERE 1=1")
        args: list = []
        if asset_codes:
            sql += f" AND p.asset_code IN ({','.join('?' * len(asset_codes))})"
            args += asset_codes
        if start:
            sql += " AND p.date >= ?"; args.append(str(start))
        if end:
            sql += " AND p.date <= ?"; args.append(str(end))
        if source:
            sql += " AND p.source = ?"; args.append(source)
        if min_value is not None:
            sql += " AND p.value >= ?"; args.append(min_value)
        if max_value is not None:
            sql += " AND p.value <= ?"; args.append(max_value)
        sql += " ORDER BY p.date DESC, p.asset_code"
        if limit:
            sql += " LIMIT ?"; args.append(int(limit))
        df = pd.read_sql_query(sql, self.conn, params=args)
        if not df.empty:
            df["date"] = pd.to_datetime(df["date"])
        return df

    def get(self, price_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM prices WHERE id=?", (int(price_id),)).fetchone()
        return dict(row) if row else None

    def date_range(self) -> tuple[str | None, str | None]:
        r = self.conn.execute("SELECT MIN(date), MAX(date) FROM prices").fetchone()
        return r[0], r[1]

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]

    # ---------- UPDATE ----------
    def update_price(self, price_id: int, value: float | None = None,
                     date: str | None = None, note: str | None = None) -> bool:
        sets, args = [], []
        if value is not None:
            sets.append("value=?"); args.append(float(value))
        if date is not None:
            sets.append("date=?"); args.append(str(date))
        if note is not None:
            sets.append("note=?"); args.append(note)
        if not sets:
            return False
        sets.append("source=CASE WHEN source='manual' THEN source ELSE source || '+edited' END")
        args.append(int(price_id))  # numpy.int64 khong bind duoc vao sqlite
        try:
            with self.conn:
                cur = self.conn.execute(f"UPDATE prices SET {', '.join(sets)} WHERE id=?", args)
        except sqlite3.IntegrityError as e:
            raise ValueError(f"Cap nhat that bai: {e}") from e
        return cur.rowcount > 0

    # ---------- DELETE ----------
    def delete_price(self, price_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM prices WHERE id=?", (int(price_id),))
        return cur.rowcount > 0

    def delete_many(self, ids: list[int]) -> int:
        if not ids:
            return 0
        with self.conn:
            cur = self.conn.execute(
                f"DELETE FROM prices WHERE id IN ({','.join('?' * len(ids))})", [int(i) for i in ids])
        return cur.rowcount

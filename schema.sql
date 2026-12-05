-- Schema CSDL SQLite cho ung dung Theo doi ty gia va gia vang
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS assets (
    code  TEXT PRIMARY KEY,                 -- vd: USD, EUR, XAU_USD
    name  TEXT NOT NULL,                    -- ten hien thi
    kind  TEXT NOT NULL CHECK (kind IN ('currency','gold')),
    unit  TEXT NOT NULL                     -- vd: 'VND / 1 USD', 'USD / oz'
);

CREATE TABLE IF NOT EXISTS prices (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_code TEXT NOT NULL REFERENCES assets(code) ON DELETE CASCADE,
    date       TEXT NOT NULL,               -- ISO yyyy-mm-dd
    value      REAL NOT NULL CHECK (value > 0),
    source     TEXT NOT NULL DEFAULT 'manual',  -- frankfurter | yahoo | csv | manual | derived
    note       TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (asset_code, date)
);

CREATE INDEX IF NOT EXISTS idx_prices_asset_date ON prices(asset_code, date);

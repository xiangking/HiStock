"""DuckDB repository for HiStock local market data."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Iterator, Sequence

import duckdb

from histock.utils.env import ensure_data_dir

from .tdx_day import TdxDailyBar


LOCAL_MARKET_DB_FILENAME = "market_data.duckdb"


@dataclass(frozen=True)
class LocalDailyBar:
    symbol: str
    date: date
    open: float
    high: float
    low: float
    close: float
    amount: float
    volume: int
    asset_class: str


@dataclass(frozen=True)
class QualityCheckRow:
    run_id: str
    checked_at: datetime
    validator: str
    symbol: str
    date: date
    field: str
    local_value: float | None
    reference_value: float | None
    diff_abs: float | None
    diff_pct: float | None
    status: str
    message: str


def get_default_market_db_path() -> Path:
    return ensure_data_dir() / "market" / LOCAL_MARKET_DB_FILENAME


class LocalMarketRepository:
    """DuckDB-backed local market repository."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else get_default_market_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    @contextmanager
    def connect(self) -> Iterator[duckdb.DuckDBPyConnection]:
        conn = duckdb.connect(str(self.db_path))
        conn.execute("SET threads=1")
        conn.execute("SET preserve_insertion_order=false")
        conn.execute("SET memory_limit='2GB'")
        try:
            yield conn
        finally:
            conn.close()

    def _ensure_schema(self) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS histock_tdx_daily (
                    symbol VARCHAR NOT NULL,
                    date DATE NOT NULL,
                    open DOUBLE NOT NULL,
                    high DOUBLE NOT NULL,
                    low DOUBLE NOT NULL,
                    close DOUBLE NOT NULL,
                    amount DOUBLE NOT NULL,
                    volume BIGINT NOT NULL,
                    asset_class VARCHAR NOT NULL,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (symbol, date)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS histock_market_sync_meta (
                    key VARCHAR PRIMARY KEY,
                    value VARCHAR NOT NULL,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS histock_data_quality_checks (
                    run_id VARCHAR NOT NULL,
                    checked_at TIMESTAMP NOT NULL,
                    validator VARCHAR NOT NULL,
                    symbol VARCHAR NOT NULL,
                    date DATE NOT NULL,
                    field VARCHAR NOT NULL,
                    local_value DOUBLE,
                    reference_value DOUBLE,
                    diff_abs DOUBLE,
                    diff_pct DOUBLE,
                    status VARCHAR NOT NULL,
                    message VARCHAR NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE OR REPLACE VIEW histock_v_stock_daily AS
                SELECT *
                FROM histock_tdx_daily
                WHERE asset_class = 'stock'
                """
            )
            conn.execute(
                """
                CREATE OR REPLACE VIEW histock_v_etf_daily AS
                SELECT *
                FROM histock_tdx_daily
                WHERE asset_class = 'etf'
                """
            )
            conn.execute(
                """
                CREATE OR REPLACE VIEW histock_v_index_daily AS
                SELECT *
                FROM histock_tdx_daily
                WHERE asset_class = 'index'
                """
            )

    def import_daily_bars(self, bars: Iterable[TdxDailyBar | LocalDailyBar]) -> int:
        with self.connect() as conn:
            conn.execute("BEGIN TRANSACTION")
            try:
                imported_rows = 0
                batch: list[tuple[object, ...]] = []
                for bar in bars:
                    batch.append(
                        (
                            bar.symbol,
                            bar.date,
                            bar.open,
                            bar.high,
                            bar.low,
                            bar.close,
                            bar.amount,
                            bar.volume,
                            bar.asset_class,
                        )
                    )
                    if len(batch) >= 5000:
                        self._insert_daily_bar_batch(conn, batch)
                        imported_rows += len(batch)
                        batch.clear()

                if batch:
                    self._insert_daily_bar_batch(conn, batch)
                    imported_rows += len(batch)

                if imported_rows == 0:
                    conn.execute("ROLLBACK")
                    return 0

                conn.execute(
                    """
                    INSERT OR REPLACE INTO histock_market_sync_meta (key, value)
                    VALUES ('last_daily_import_at', ?)
                    """,
                    [datetime.now().isoformat(timespec="seconds")],
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return imported_rows

    def _insert_daily_bar_batch(
        self,
        conn: duckdb.DuckDBPyConnection,
        rows: Sequence[tuple[object, ...]],
    ) -> None:
        conn.executemany(
            """
            INSERT OR REPLACE INTO histock_tdx_daily (
                symbol, date, open, high, low, close, amount, volume, asset_class
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    def query_daily_bars(
        self,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[LocalDailyBar]:
        where = ["symbol = ?"]
        params: list[object] = [symbol]
        if start_date:
            where.append("date >= ?")
            params.append(start_date)
        if end_date:
            where.append("date <= ?")
            params.append(end_date)

        with self.connect() as conn:
            results = conn.execute(
                f"""
                SELECT symbol, date, open, high, low, close, amount, volume, asset_class
                FROM histock_tdx_daily
                WHERE {" AND ".join(where)}
                ORDER BY date ASC
                """,
                params,
            ).fetchall()

        return [
            LocalDailyBar(
                symbol=row[0],
                date=row[1],
                open=row[2],
                high=row[3],
                low=row[4],
                close=row[5],
                amount=row[6],
                volume=row[7],
                asset_class=row[8],
            )
            for row in results
        ]

    def get_latest_daily_bar(self, symbol: str) -> LocalDailyBar | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT symbol, date, open, high, low, close, amount, volume, asset_class
                FROM histock_tdx_daily
                WHERE symbol = ?
                ORDER BY date DESC
                LIMIT 1
                """,
                [symbol],
            ).fetchone()

        if not row:
            return None
        return LocalDailyBar(
            symbol=row[0],
            date=row[1],
            open=row[2],
            high=row[3],
            low=row[4],
            close=row[5],
            amount=row[6],
            volume=row[7],
            asset_class=row[8],
        )

    def get_symbols(self, asset_classes: Sequence[str] | None = None) -> list[str]:
        params: list[object] = []
        where = ""
        if asset_classes:
            placeholders = ",".join(["?"] * len(asset_classes))
            where = f"WHERE asset_class IN ({placeholders})"
            params.extend(asset_classes)

        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT DISTINCT symbol
                FROM histock_tdx_daily
                {where}
                ORDER BY symbol
                """,
                params,
            ).fetchall()
        return [row[0] for row in rows]

    def get_latest_date(self) -> date | None:
        with self.connect() as conn:
            row = conn.execute("SELECT max(date) FROM histock_tdx_daily").fetchone()
        return row[0] if row and row[0] else None

    def save_quality_checks(self, checks: Iterable[QualityCheckRow]) -> int:
        rows = [
            (
                check.run_id,
                check.checked_at,
                check.validator,
                check.symbol,
                check.date,
                check.field,
                check.local_value,
                check.reference_value,
                check.diff_abs,
                check.diff_pct,
                check.status,
                check.message,
            )
            for check in checks
        ]
        if not rows:
            return 0

        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO histock_data_quality_checks (
                    run_id, checked_at, validator, symbol, date, field,
                    local_value, reference_value, diff_abs, diff_pct, status, message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

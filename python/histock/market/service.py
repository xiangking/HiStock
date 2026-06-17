"""Local A-share market data service."""

from __future__ import annotations

import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

import requests
from loguru import logger

from .repository import LocalDailyBar, LocalMarketRepository
from .symbols import internal_to_tdx_symbol, tdx_to_internal_ticker
from .tdx_day import parse_day_dir

TDX_FULL_DAILY_ZIP_URL = "https://data.tdx.com.cn/vipdoc/hsjday.zip"


@dataclass(frozen=True)
class LocalMarketSyncResult:
    imported_rows: int
    db_path: Path
    latest_date: date | None


class LocalMarketDataService:
    """Service for maintaining and querying the local TDX daily market database."""

    def __init__(self, repository: LocalMarketRepository | None = None):
        self.repository = repository or LocalMarketRepository()

    @property
    def db_path(self) -> Path:
        return self.repository.db_path

    def import_tdx_day_dir(self, day_file_dir: str | Path) -> LocalMarketSyncResult:
        """Import TDX .day files from a directory into the local DuckDB database."""
        bars = parse_day_dir(day_file_dir)
        imported_rows = self.repository.import_daily_bars(bars)
        latest_date = self.repository.get_latest_date()
        logger.info(
            "Imported {} TDX daily rows into local market database {}",
            imported_rows,
            self.db_path,
        )
        return LocalMarketSyncResult(
            imported_rows=imported_rows,
            db_path=self.db_path,
            latest_date=latest_date,
        )

    def download_and_import_full_daily_package(
        self,
        url: str = TDX_FULL_DAILY_ZIP_URL,
        timeout: int = 120,
    ) -> LocalMarketSyncResult:
        """Download the full TDX daily package and import all .day files."""
        with tempfile.TemporaryDirectory(prefix="histock-tdx-daily-") as tmp:
            tmp_path = Path(tmp)
            archive_path = tmp_path / "hsjday.zip"
            extract_dir = tmp_path / "vipdoc"
            extract_dir.mkdir(parents=True, exist_ok=True)

            logger.info("Downloading TDX daily package from {}", url)
            with requests.get(url, stream=True, timeout=timeout) as response:
                response.raise_for_status()
                with archive_path.open("wb") as output:
                    shutil.copyfileobj(response.raw, output)

            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(extract_dir)

            return self.import_tdx_day_dir(extract_dir)

    def ensure_full_daily_package_imported(
        self,
        url: str = TDX_FULL_DAILY_ZIP_URL,
        timeout: int = 120,
    ) -> LocalMarketSyncResult | None:
        """Import the full daily package once when the local database is empty."""
        latest_date = self.repository.get_latest_date()
        if latest_date is not None:
            logger.info(
                "Local TDX daily database already initialized at latest_date={}",
                latest_date,
            )
            return None

        logger.info("Local TDX daily database is empty; running first-start sync")
        return self.download_and_import_full_daily_package(url=url, timeout=timeout)

    def get_latest_price(self, ticker: str) -> LocalDailyBar | None:
        symbol = internal_to_tdx_symbol(ticker)
        return self.repository.get_latest_daily_bar(symbol)

    def get_historical_prices(
        self,
        ticker: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[LocalDailyBar]:
        symbol = internal_to_tdx_symbol(ticker)
        return self.repository.query_daily_bars(symbol, start_date, end_date)

    def search_symbols(self, query: str, limit: int = 20) -> list[str]:
        normalized = query.strip().lower()
        if not normalized:
            return []

        matches: list[str] = []
        for symbol in self.repository.get_symbols(["stock", "index", "etf"]):
            if normalized in symbol.lower() or normalized in tdx_to_internal_ticker(
                symbol
            ).lower():
                matches.append(symbol)
            if len(matches) >= limit:
                break
        return matches

    def get_symbols(self, asset_classes: Iterable[str] | None = None) -> list[str]:
        return self.repository.get_symbols(list(asset_classes) if asset_classes else None)


_local_market_data_service: LocalMarketDataService | None = None


def get_local_market_data_service() -> LocalMarketDataService:
    global _local_market_data_service
    if _local_market_data_service is None:
        _local_market_data_service = LocalMarketDataService()
    return _local_market_data_service

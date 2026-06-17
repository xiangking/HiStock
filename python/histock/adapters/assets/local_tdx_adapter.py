"""Local TDX DuckDB adapter for A-share daily market data."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from histock.market.service import LocalMarketDataService, get_local_market_data_service
from histock.market.symbols import internal_to_tdx_symbol, tdx_to_internal_ticker

from .base import AdapterCapability, BaseDataAdapter
from .types import (
    Asset,
    AssetPrice,
    AssetSearchQuery,
    AssetSearchResult,
    AssetType,
    DataSource,
    Exchange,
    LocalizedName,
    MarketInfo,
    MarketStatus,
)


_ASSET_CLASS_TO_TYPE = {
    "stock": AssetType.STOCK,
    "etf": AssetType.ETF,
    "index": AssetType.INDEX,
}


class LocalTDXAdapter(BaseDataAdapter):
    """Adapter backed by HiStock's local TDX DuckDB daily database."""

    def __init__(self, service: LocalMarketDataService | None = None, **kwargs):
        self.service = service or get_local_market_data_service()
        super().__init__(DataSource.TDX_LOCAL, **kwargs)

    def _initialize(self) -> None:
        self.exchange_mapping = {
            Exchange.SSE: "sh",
            Exchange.SZSE: "sz",
            Exchange.BSE: "bj",
        }

    def search_assets(self, query: AssetSearchQuery) -> List[AssetSearchResult]:
        matches = self.service.search_symbols(query.query, limit=query.limit)
        results: list[AssetSearchResult] = []
        for symbol in matches:
            internal_ticker = tdx_to_internal_ticker(symbol)
            latest = self.service.repository.get_latest_daily_bar(symbol)
            asset_type = _ASSET_CLASS_TO_TYPE.get(
                latest.asset_class if latest else "stock",
                AssetType.STOCK,
            )
            results.append(
                AssetSearchResult(
                    ticker=internal_ticker,
                    asset_type=asset_type,
                    names={"en-US": internal_ticker, "zh-CN": internal_ticker},
                    exchange=internal_ticker.split(":", 1)[0],
                    country="CN",
                    relevance_score=1.0,
                )
            )
        return results

    def get_asset_info(self, ticker: str) -> Optional[Asset]:
        try:
            symbol = internal_to_tdx_symbol(ticker)
        except ValueError:
            return None

        latest = self.service.repository.get_latest_daily_bar(symbol)
        if latest is None:
            return None

        asset_type = _ASSET_CLASS_TO_TYPE.get(latest.asset_class, AssetType.STOCK)
        names = LocalizedName()
        names.set_name("en-US", ticker.upper())
        names.set_name("zh-CN", ticker.upper())

        asset = Asset(
            ticker=ticker,
            asset_type=asset_type,
            names=names,
            market_info=MarketInfo(
                exchange=ticker.split(":", 1)[0],
                country="CN",
                currency="CNY",
                timezone="Asia/Shanghai",
                market_status=MarketStatus.UNKNOWN,
            ),
        )
        asset.set_source_ticker(DataSource.TDX_LOCAL, symbol)
        asset.add_property("asset_class", latest.asset_class)
        asset.add_property("local_market_db", str(self.service.db_path))
        return asset

    def get_real_time_price(self, ticker: str) -> Optional[AssetPrice]:
        latest = self.service.get_latest_price(ticker)
        if latest is None:
            return None

        return AssetPrice(
            ticker=ticker.upper(),
            price=Decimal(str(latest.close)),
            currency="CNY",
            timestamp=datetime.combine(latest.date, datetime.min.time()),
            open_price=Decimal(str(latest.open)),
            high_price=Decimal(str(latest.high)),
            low_price=Decimal(str(latest.low)),
            close_price=Decimal(str(latest.close)),
            volume=Decimal(str(latest.volume)),
            source=DataSource.TDX_LOCAL,
        )

    def get_historical_prices(
        self,
        ticker: str,
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d",
    ) -> List[AssetPrice]:
        if interval != "1d":
            return []

        bars = self.service.get_historical_prices(
            ticker=ticker,
            start_date=start_date.date(),
            end_date=end_date.date(),
        )
        return [
            AssetPrice(
                ticker=ticker.upper(),
                price=Decimal(str(bar.close)),
                currency="CNY",
                timestamp=datetime.combine(bar.date, datetime.min.time()),
                open_price=Decimal(str(bar.open)),
                high_price=Decimal(str(bar.high)),
                low_price=Decimal(str(bar.low)),
                close_price=Decimal(str(bar.close)),
                volume=Decimal(str(bar.volume)),
                source=DataSource.TDX_LOCAL,
            )
            for bar in bars
        ]

    def convert_to_source_ticker(self, internal_ticker: str) -> str:
        return internal_to_tdx_symbol(internal_ticker)

    def convert_to_internal_ticker(
        self, source_ticker: str, default_exchange: Optional[str] = None
    ) -> str:
        return tdx_to_internal_ticker(source_ticker)

    def validate_ticker(self, ticker: str) -> bool:
        try:
            internal_to_tdx_symbol(ticker)
        except ValueError:
            return False
        return True

    def get_capabilities(self) -> List[AdapterCapability]:
        cn_exchanges = {Exchange.SSE, Exchange.SZSE, Exchange.BSE}
        return [
            AdapterCapability(AssetType.STOCK, cn_exchanges),
            AdapterCapability(AssetType.ETF, cn_exchanges),
            AdapterCapability(AssetType.INDEX, cn_exchanges),
        ]

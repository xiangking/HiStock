from __future__ import annotations

import struct
from datetime import date, datetime
from decimal import Decimal

from histock.adapters.assets.types import AssetPrice, DataSource
from histock.market.repository import LocalDailyBar, LocalMarketRepository
from histock.market import repository as market_repository_module
from histock.server.config import settings as server_settings_module
from histock.utils import env as env_module
from histock.market.service import LocalMarketDataService, LocalMarketSyncResult
from histock.market.tdx_day import parse_day_file
from histock.market.validation import BaoStockQualityValidator
from histock.server.services.data_source_service import (
    DATA_SOURCE_DEFINITIONS,
    DataSourceSettingsService,
)
from histock.server.services.assets.asset_service import AssetService
from histock.server.services.realtime_quote_service import (
    EastMoneyClassificationProvider,
    EastMoneySearchProvider,
    EastMoneyHistoryProvider,
    RealtimeQuote,
    RealtimeQuoteService,
    TencentQuoteProvider,
    TencentHistoryProvider,
    normalize_ticker,
)
from histock.services import factor_service as factor_service_module
from histock.services.factor_service import FactorService


def _write_day_record(path, raw_date: int, volume: int = 123400):
    path.write_bytes(
        struct.pack(
            "<IIIIIfII",
            raw_date,
            1000,
            1100,
            900,
            1050,
            123456.0,
            volume,
            0,
        )
    )


def test_parse_tdx_day_file(tmp_path):
    day_file = tmp_path / "sh600000.day"
    _write_day_record(day_file, 20240603)

    bars = parse_day_file(day_file)

    assert len(bars) == 1
    assert bars[0].symbol == "sh600000"
    assert bars[0].date == date(2024, 6, 3)
    assert bars[0].open == 10.0
    assert bars[0].high == 11.0
    assert bars[0].low == 9.0
    assert bars[0].close == 10.5
    assert bars[0].volume == 123400


def test_repository_import_and_query(tmp_path):
    repository = LocalMarketRepository(tmp_path / "market.duckdb")
    imported = repository.import_daily_bars(
        [
            LocalDailyBar(
                symbol="sh600000",
                date=date(2024, 6, 3),
                open=10.0,
                high=11.0,
                low=9.0,
                close=10.5,
                amount=123456.0,
                volume=123400,
                asset_class="stock",
            )
        ]
    )

    assert imported == 1
    latest = repository.get_latest_daily_bar("sh600000")
    assert latest is not None
    assert latest.close == 10.5
    assert repository.get_latest_date() == date(2024, 6, 3)


class _FakeBaoStockAdapter:
    def get_historical_prices(self, ticker, start_date, end_date, interval="1d"):
        return [
            AssetPrice(
                ticker=ticker,
                price=Decimal("10.50"),
                currency="CNY",
                timestamp=datetime(2024, 6, 3),
                open_price=Decimal("10.00"),
                high_price=Decimal("11.00"),
                low_price=Decimal("9.00"),
                close_price=Decimal("10.50"),
                volume=Decimal("1234"),
                source=DataSource.BAOSTOCK,
            )
        ]


def test_baostock_validator_flags_100x_volume_difference(tmp_path):
    repository = LocalMarketRepository(tmp_path / "market.duckdb")
    repository.import_daily_bars(
        [
            LocalDailyBar(
                symbol="sh600000",
                date=date(2024, 6, 3),
                open=10.0,
                high=11.0,
                low=9.0,
                close=10.5,
                amount=123456.0,
                volume=123400,
                asset_class="stock",
            )
        ]
    )
    validator = BaoStockQualityValidator(
        repository=repository,
        baostock_adapter=_FakeBaoStockAdapter(),
    )

    summary = validator.validate_symbols(
        symbols=["sh600000"],
        start_date=date(2024, 6, 3),
        end_date=date(2024, 6, 3),
    )

    assert summary.checked_rows == 1
    assert summary.failed_checks == 1
    with repository.connect() as conn:
        row = conn.execute(
            """
            SELECT message
            FROM histock_data_quality_checks
            WHERE field = 'volume'
            """
        ).fetchone()
    assert row[0] == "Volume differs by roughly 100x; check share/lot units"


def test_local_market_service_searches_imported_symbols(tmp_path):
    repository = LocalMarketRepository(tmp_path / "market.duckdb")
    service = LocalMarketDataService(repository)
    repository.import_daily_bars(
        [
            LocalDailyBar(
                symbol="sh600000",
                date=date(2024, 6, 3),
                open=10.0,
                high=11.0,
                low=9.0,
                close=10.5,
                amount=123456.0,
                volume=123400,
                asset_class="stock",
            )
        ]
    )

    assert service.search_symbols("600000") == ["sh600000"]
    assert service.get_latest_price("SSE:600000").close == 10.5


def test_local_market_service_first_start_sync_runs_only_when_empty(tmp_path):
    repository = LocalMarketRepository(tmp_path / "market.duckdb")
    service = LocalMarketDataService(repository)
    calls = []

    def fake_download(url, timeout):
        calls.append((url, timeout))
        repository.import_daily_bars(
            [
                LocalDailyBar(
                    symbol="sh600000",
                    date=date(2024, 6, 3),
                    open=10.0,
                    high=11.0,
                    low=9.0,
                    close=10.5,
                    amount=123456.0,
                    volume=123400,
                    asset_class="stock",
                )
            ]
        )
        return LocalMarketSyncResult(
            imported_rows=1,
            db_path=repository.db_path,
            latest_date=repository.get_latest_date(),
        )

    service.download_and_import_full_daily_package = fake_download

    result = service.ensure_full_daily_package_imported(
        url="https://example.com/tdx.zip",
        timeout=7,
    )
    second_result = service.ensure_full_daily_package_imported()

    assert result is not None
    assert second_result is None
    assert calls == [("https://example.com/tdx.zip", 7)]


def test_configured_data_dir_controls_default_database_paths(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    data_dir = tmp_path / "data"

    monkeypatch.setattr(env_module, "get_system_env_dir", lambda: config_dir)
    env_module.save_data_dir(data_dir)

    server_settings_module.get_settings.cache_clear()

    settings = server_settings_module.Settings()
    market_db_path = market_repository_module.get_default_market_db_path()

    assert settings.DATABASE_URL == f"sqlite:///{data_dir / 'histock.db'}"
    assert market_db_path == data_dir / "market" / "market_data.duckdb"


def test_akshare_is_not_startup_enabled_by_default(tmp_path):
    service = DataSourceSettingsService(tmp_path / "data_sources.json")
    sources = {source["id"]: source for source in service.list_sources()}

    assert sources["tdx_local"]["startup_enabled"] is True
    assert sources["akshare"]["startup_enabled"] is False
    assert sources["baostock"]["startup_enabled"] is False
    assert next(
        source
        for source in DATA_SOURCE_DEFINITIONS
        if source.id == "akshare"
    ).default_startup_enabled is False
    assert next(
        source
        for source in DATA_SOURCE_DEFINITIONS
        if source.id == "baostock"
    ).default_startup_enabled is False


def test_factor_service_uses_local_daily_data_without_akshare(monkeypatch):
    bars = [
        LocalDailyBar(
            symbol="sh600000",
            date=date(2024, 6, 3),
            open=10.0,
            high=11.0,
            low=9.0,
            close=10.0,
            amount=100000.0,
            volume=10000,
            asset_class="stock",
        ),
        LocalDailyBar(
            symbol="sh600000",
            date=date(2024, 6, 4),
            open=10.0,
            high=12.0,
            low=9.5,
            close=11.0,
            amount=110000.0,
            volume=11000,
            asset_class="stock",
        ),
        LocalDailyBar(
            symbol="sh600000",
            date=date(2024, 6, 5),
            open=11.0,
            high=13.0,
            low=10.5,
            close=12.0,
            amount=120000.0,
            volume=12000,
            asset_class="stock",
        ),
    ]

    class FakeLocalMarketDataService:
        def get_historical_prices(self, ticker):
            assert ticker == "SSE:600000"
            return bars

    monkeypatch.delenv("HISTOCK_ENABLE_AKSHARE_FALLBACK", raising=False)
    monkeypatch.setattr(
        factor_service_module,
        "get_local_market_data_service",
        lambda: FakeLocalMarketDataService(),
    )

    service = FactorService()
    result = service.evaluate_formula(
        formula="CLOSE > MA(CLOSE, 2)",
        symbol="SSE:600000",
        interval="daily",
        required_window=2,
    )

    assert result["success"] is True
    assert result["signal"] is True
    assert result["interval"] == "daily"


def test_realtime_quote_service_normalizes_common_ticker_inputs():
    assert normalize_ticker("600000") == "SSE:600000"
    assert normalize_ticker("sh600000") == "SSE:600000"
    assert normalize_ticker("SZSE:000001") == "SZSE:000001"


def test_realtime_quote_service_uses_provider_chain():
    class EmptyProvider:
        def get_quote(self, ticker):
            return None

    class FakeProvider:
        def get_quote(self, ticker):
            return RealtimeQuote(
                ticker=ticker,
                symbol="600000",
                name="浦发银行",
                price=Decimal("9.46"),
                currency="CNY",
                timestamp=datetime(2026, 6, 16, 15, 0, 0),
                source="fake_quote",
            )

    service = RealtimeQuoteService([EmptyProvider(), FakeProvider()])
    quote = service.get_quote("600000")

    assert quote is not None
    assert quote.ticker == "SSE:600000"
    assert quote.name == "浦发银行"
    assert quote.price == Decimal("9.46")


def test_tencent_quote_provider_maps_amplitude_and_turnover_rate(monkeypatch):
    fields = [""] * 87
    fields[1] = "新易盛"
    fields[2] = "300502"
    fields[3] = "549.00"
    fields[4] = "540.49"
    fields[5] = "541.51"
    fields[30] = "20260616161454"
    fields[31] = "8.51"
    fields[32] = "1.57"
    fields[33] = "561.77"
    fields[34] = "535.01"
    fields[35] = "549.00/405700/22245143840"
    fields[36] = "405700"
    fields[38] = "3.23"
    fields[43] = "4.95"

    class FakeResponse:
        content = ('v_sz300502="' + "~".join(fields) + '";').encode("gb18030")

        def raise_for_status(self):
            return None

    def fake_get(url, timeout, headers):
        assert url.endswith("q=sz300502")
        return FakeResponse()

    monkeypatch.setattr(
        "histock.server.services.realtime_quote_service.requests.get",
        fake_get,
    )

    quote = TencentQuoteProvider().get_quote("SZSE:300502")

    assert quote is not None
    assert quote.amplitude == Decimal("4.95")
    assert quote.turnover_rate == Decimal("3.23")


def test_eastmoney_search_provider_maps_a_share_result(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "QuotationCodeTable": {
                    "Data": [
                        {
                            "Code": "300502",
                            "Name": "新易盛",
                            "Classify": "AStock",
                            "MktNum": "0",
                        }
                    ]
                }
            }

    def fake_get(url, params, timeout, headers):
        assert params["input"] == "新易盛"
        assert params["count"] == "20"
        return FakeResponse()

    monkeypatch.setattr(
        "histock.server.services.realtime_quote_service.requests.get",
        fake_get,
    )

    results = EastMoneySearchProvider().search("新易盛")

    assert len(results) == 1
    assert results[0].ticker == "SZSE:300502"
    assert results[0].name == "新易盛"


def test_eastmoney_classification_provider_maps_board_and_profile(monkeypatch):
    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    def fake_get(url, params, timeout, headers):
        assert params["code"] == "SZ300502"
        if "CompanySurvey" in url:
            return FakeResponse(
                {
                    "jbzl": [
                        {
                            "EM2016": "信息技术-通信设备-通信传输设备",
                            "INDUSTRYCSRC1": "制造业-计算机、通信和其他电子设备制造业",
                            "ORG_PROFILE": "领先的光模块解决方案与服务提供商。",
                        }
                    ]
                }
            )
        return FakeResponse(
            {
                "ssbk": [
                    {"BOARD_NAME": "通信", "BOARD_RANK": 1},
                    {"BOARD_NAME": "通信设备", "BOARD_RANK": 2},
                ]
            }
        )

    monkeypatch.setattr(
        "histock.server.services.realtime_quote_service.requests.get",
        fake_get,
    )

    result = EastMoneyClassificationProvider().get_classification("SZSE:300502")

    assert result is not None
    assert result.sector == "通信设备-通信传输设备"
    assert result.industry == "制造业-计算机、通信和其他电子设备制造业"
    assert result.business_summary == "领先的光模块解决方案与服务提供商。"


def test_asset_service_detail_falls_back_to_realtime_quote():
    class EmptyAdapterManager:
        def get_asset_info(self, ticker):
            assert ticker == "SZSE:300502"
            return None

    class FakeRealtimeQuoteService:
        def get_quote(self, ticker):
            assert ticker == "SZSE:300502"
            return RealtimeQuote(
                ticker=ticker,
                symbol="300502",
                name="新易盛",
                price=Decimal("549.00"),
                currency="CNY",
                timestamp=datetime(2026, 6, 16, 15, 0, 0),
                change=Decimal("8.45"),
                change_percent=Decimal("1.57"),
                turnover_rate=Decimal("3.23"),
                volume_ratio=Decimal("0.78"),
                pe_ratio=Decimal("68.83"),
                pb_ratio=Decimal("39.43"),
                market_cap=Decimal("765447000000"),
                circulating_market_cap=Decimal("688579000000"),
                source="fake_quote",
            )

    service = AssetService()
    service.adapter_manager = EmptyAdapterManager()
    service.realtime_quote_service = FakeRealtimeQuoteService()

    result = service.get_asset_info("SZSE:300502", language="zh_CN")

    assert result["success"] is True
    assert result["ticker"] == "SZSE:300502"
    assert result["display_name"] == "新易盛"
    assert result["asset_type"] == "stock"
    assert result["market_info"]["currency"] == "CNY"
    assert result["properties"]["price"] == "549.00"
    assert result["properties"]["turnover_rate"] == "3.23"
    assert result["properties"]["volume_ratio"] == "0.78"
    assert result["properties"]["pe_ratio"] == "68.83"
    assert result["properties"]["pb_ratio"] == "39.43"
    assert result["properties"]["market_cap"] == "765447000000"
    assert result["properties"]["circulating_market_cap"] == "688579000000"


def test_asset_service_detail_prefers_realtime_quote():
    class FailingAdapterManager:
        def get_asset_info(self, ticker):
            raise AssertionError("adapter manager should not be queried first")

    class FakeRealtimeQuoteService:
        def get_quote(self, ticker):
            assert ticker == "SZSE:300502"
            return RealtimeQuote(
                ticker=ticker,
                symbol="300502",
                name="新易盛",
                price=Decimal("549.00"),
                currency="CNY",
                timestamp=datetime(2026, 6, 16, 15, 0, 0),
                source="fake_quote",
            )

    service = AssetService()
    service.adapter_manager = FailingAdapterManager()
    service.realtime_quote_service = FakeRealtimeQuoteService()

    result = service.get_asset_info("SZSE:300502", language="zh_CN")

    assert result["success"] is True
    assert result["display_name"] == "新易盛"


def test_asset_service_history_falls_back_to_realtime_quote():
    class EmptyAdapterManager:
        def get_historical_prices(self, ticker, start_date, end_date, interval):
            assert ticker == "SZSE:300502"
            return []

    class FakeRealtimeQuoteService:
        def get_quote(self, ticker):
            assert ticker == "SZSE:300502"
            return RealtimeQuote(
                ticker=ticker,
                symbol="300502",
                name="新易盛",
                price=Decimal("549.00"),
                currency="CNY",
                timestamp=datetime(2026, 6, 16, 15, 0, 0),
                source="fake_quote",
            )

    service = AssetService()
    service.adapter_manager = EmptyAdapterManager()
    service.realtime_quote_service = FakeRealtimeQuoteService()

    result = service.get_historical_prices(
        "SZSE:300502",
        start_date=datetime(2026, 6, 9),
        end_date=datetime(2026, 6, 16),
        interval="1h",
        language="zh_CN",
    )

    assert result["success"] is True
    assert result["ticker"] == "SZSE:300502"
    assert result["currency"] == "CNY"
    assert result["count"] == 1
    assert result["prices"][0]["price"] == 549.00
    assert result["prices"][0]["source"] == "fake_quote"


def test_asset_service_history_uses_realtime_history_when_available():
    class EmptyAdapterManager:
        def get_historical_prices(self, ticker, start_date, end_date, interval):
            assert ticker == "SZSE:300502"
            return []

    class FakeRealtimeQuoteService:
        def get_historical_prices(self, ticker, start_date, end_date, interval):
            assert ticker == "SZSE:300502"
            class FakeHistoryPoint:
                def __init__(self, price, timestamp):
                    self.ticker = ticker
                    self.price = Decimal(price)
                    self.currency = "CNY"
                    self.timestamp = timestamp
                    self.open_price = Decimal(price)
                    self.high_price = Decimal(price)
                    self.low_price = Decimal(price)
                    self.close_price = Decimal(price)
                    self.volume = Decimal("1")
                    self.change = None
                    self.change_percent = None
                    self.source = "fake_history"

            return [
                FakeHistoryPoint("548.00", datetime(2026, 6, 16, 14, 0, 0)),
                FakeHistoryPoint("549.00", datetime(2026, 6, 16, 15, 0, 0)),
            ]

        def get_quote(self, ticker):
            raise AssertionError("get_quote should not be used when history exists")

    service = AssetService()
    service.adapter_manager = EmptyAdapterManager()
    service.realtime_quote_service = FakeRealtimeQuoteService()

    result = service.get_historical_prices(
        "SZSE:300502",
        start_date=datetime(2026, 6, 9),
        end_date=datetime(2026, 6, 16),
        interval="1h",
        language="zh_CN",
    )

    assert result["success"] is True
    assert result["count"] == 2
    assert [item["price"] for item in result["prices"]] == [548.0, 549.0]
    assert result["prices"][0]["source"] == "fake_history"


def test_asset_service_multiple_prices_prefers_realtime_quote():
    class EmptyAdapterManager:
        def get_multiple_prices(self, tickers):
            assert tickers == []
            return {}

    class FakeRealtimeQuoteService:
        def get_quote(self, ticker):
            assert ticker == "SZSE:300502"
            return RealtimeQuote(
                ticker=ticker,
                symbol="300502",
                name="新易盛",
                price=Decimal("549.00"),
                currency="CNY",
                timestamp=datetime(2026, 6, 16, 15, 0, 0),
                change=Decimal("8.45"),
                change_percent=Decimal("1.57"),
                source="fake_quote",
            )

    service = AssetService()
    service.adapter_manager = EmptyAdapterManager()
    service.realtime_quote_service = FakeRealtimeQuoteService()

    result = service.get_multiple_prices(["SZSE:300502"], language="zh_CN")

    assert result["success"] is True
    assert result["count"] == 1
    assert result["prices"]["SZSE:300502"]["price"] == 549.00
    assert result["prices"]["SZSE:300502"]["source"] == "fake_quote"


def test_eastmoney_history_provider_parses_intraday_and_daily_data(monkeypatch):
    provider = EastMoneyHistoryProvider()

    def fake_request(url, params, timeout):
        if "trends2" in url:
            return {
                "trends": [
                    "2026-06-16 09:30,541.51,541.51,541.51,541.51,4925,266693133.00,541.510",
                    "2026-06-16 09:31,541.11,541.71,541.88,535.08,12281,662905488.00,540.265",
                ]
            }
        if params.get("klt") == "60":
            return {
                "klines": [
                    "2026-06-09 10:30,534.21,539.36,557.06,526.43,182552,13920795378.00,5.92,4.30,22.22,2.04",
                    "2026-06-09 11:30,539.36,549.29,549.93,536.70,41189,3136809700.00,2.45,1.84,9.93,0.46",
                ]
            }
        return {
            "klines": [
                "2026-05-18,427.14,427.80,440.19,422.86,292637,17654635423.00,3.98,-1.66,-7.24,3.31",
                "2026-05-19,427.51,408.21,427.79,399.51,339052,19397536342.00,6.61,-4.58,-19.59,3.83",
            ]
        }

    monkeypatch.setattr(provider, "_request", fake_request)

    intraday = provider.get_historical_prices(
        "SZSE:300502",
        start_date=datetime(2026, 6, 16, 9, 30, 0),
        end_date=datetime(2026, 6, 16, 15, 0, 0),
        interval="1m",
    )
    assert len(intraday) == 2
    assert intraday[0].ticker == "SZSE:300502"
    assert intraday[0].source.startswith("eastmoney_history_")
    assert intraday[-1].price > intraday[0].price

    hourly = provider.get_historical_prices(
        "SZSE:300502",
        start_date=datetime(2026, 6, 9),
        end_date=datetime(2026, 6, 16),
        interval="1h",
    )
    assert len(hourly) == 2
    assert hourly[0].price < hourly[-1].price

    daily = provider.get_historical_prices(
        "SZSE:300502",
        start_date=datetime(2026, 5, 16),
        end_date=datetime(2026, 6, 16),
        interval="1d",
    )
    assert len(daily) == 2
    assert daily[0].timestamp < daily[-1].timestamp


def test_tencent_history_provider_parses_daily_and_intraday_data(monkeypatch):
    provider = TencentHistoryProvider()

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    def fake_get(url, params, timeout, headers):
        if "fqkline" in url:
            return FakeResponse(
                {
                    "data": {
                        "sz300502": {
                            "qfqday": [
                                ["2026-06-13", "540.00", "545.00", "550.00", "535.00", "1000"],
                                ["2026-06-16", "545.00", "549.00", "551.00", "540.00", "1200"],
                            ]
                        }
                    }
                }
            )
        return FakeResponse(
            {
                "data": {
                    "sz300502": {
                        "data": [
                            {
                                "date": "20260616",
                                "data": [
                                    "0930 541.51 4925 266693675.00",
                                    "0931 541.71 17206 929579170.22",
                                ],
                            }
                        ]
                    }
                }
            }
        )

    monkeypatch.setattr("histock.server.services.realtime_quote_service.requests.get", fake_get)

    intraday = provider.get_historical_prices(
        "SZSE:300502",
        start_date=datetime(2026, 6, 16, 9, 30),
        end_date=datetime(2026, 6, 16, 15, 0),
        interval="1m",
    )
    assert len(intraday) == 2
    assert intraday[0].source == "tencent_history_1m"

    daily = provider.get_historical_prices(
        "SZSE:300502",
        start_date=datetime(2026, 6, 1),
        end_date=datetime(2026, 6, 16, 23, 59),
        interval="1h",
    )
    assert len(daily) == 2
    assert daily[-1].price == Decimal("549.00")

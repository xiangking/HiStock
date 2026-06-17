"""Lightweight realtime quote providers for local desktop usage."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Iterable

import requests
from loguru import logger


@dataclass(frozen=True)
class RealtimeQuote:
    ticker: str
    symbol: str
    name: str
    price: Decimal
    currency: str
    timestamp: datetime
    open_price: Decimal | None = None
    high_price: Decimal | None = None
    low_price: Decimal | None = None
    prev_close: Decimal | None = None
    volume: Decimal | None = None
    amount: Decimal | None = None
    change: Decimal | None = None
    change_percent: Decimal | None = None
    amplitude: Decimal | None = None
    turnover_rate: Decimal | None = None
    volume_ratio: Decimal | None = None
    pe_ratio: Decimal | None = None
    pb_ratio: Decimal | None = None
    market_cap: Decimal | None = None
    circulating_market_cap: Decimal | None = None
    source: str = "realtime_quote"


@dataclass(frozen=True)
class RealtimeSearchResult:
    ticker: str
    symbol: str
    name: str
    asset_type: str
    exchange: str
    country: str
    source: str = "realtime_search"


@dataclass(frozen=True)
class RealtimeHistoricalPrice:
    ticker: str
    timestamp: datetime
    price: Decimal
    currency: str
    open_price: Decimal | None = None
    high_price: Decimal | None = None
    low_price: Decimal | None = None
    close_price: Decimal | None = None
    volume: Decimal | None = None
    change: Decimal | None = None
    change_percent: Decimal | None = None
    source: str = "realtime_history"


@dataclass(frozen=True)
class AssetClassification:
    ticker: str
    sector: str | None = None
    industry: str | None = None
    business_summary: str | None = None
    source: str = "eastmoney_classification"


def _to_decimal(value: object, scale: Decimal | int = 1) -> Decimal | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-", "None", "null"}:
        return None
    try:
        return Decimal(text) / Decimal(str(scale))
    except (InvalidOperation, ValueError):
        return None


def _infer_cn_exchange(code: str) -> str | None:
    if code.startswith(("5", "6", "9")):
        return "SSE"
    if code.startswith(("0", "1", "2", "3")):
        return "SZSE"
    if code.startswith(("4", "8", "9")):
        return "BSE"
    return None


def normalize_ticker(value: str) -> str | None:
    """Normalize common user inputs into HiStock ticker format."""
    raw = value.strip()
    if not raw:
        return None

    upper = raw.upper()
    if ":" in upper:
        exchange, symbol = upper.split(":", 1)
        if exchange in {"SSE", "SZSE", "BSE", "HKEX", "NASDAQ", "NYSE", "AMEX"}:
            return f"{exchange}:{symbol}"
        return None

    lower = raw.lower()
    if len(lower) >= 4 and lower[:2] in {"sh", "sz", "bj"}:
        exchange = {"sh": "SSE", "sz": "SZSE", "bj": "BSE"}[lower[:2]]
        return f"{exchange}:{lower[2:].upper()}"

    if len(raw) == 6 and raw.isdigit():
        exchange = _infer_cn_exchange(raw)
        return f"{exchange}:{raw}" if exchange else None

    if len(raw) == 5 and raw.isdigit():
        return f"HKEX:{raw}"

    if re.fullmatch(r"[A-Za-z][A-Za-z0-9.\-]{0,9}", raw):
        return f"NASDAQ:{upper}"

    return None


def _tencent_symbol(ticker: str) -> str | None:
    if ":" not in ticker:
        return None
    exchange, symbol = ticker.upper().split(":", 1)
    mapping = {
        "SSE": f"sh{symbol}",
        "SZSE": f"sz{symbol}",
        "BSE": f"bj{symbol}",
        "HKEX": f"hk{symbol.zfill(5)}",
        "NASDAQ": f"us{symbol}",
        "NYSE": f"us{symbol}",
        "AMEX": f"us{symbol}",
    }
    return mapping.get(exchange)


def _eastmoney_secid(ticker: str) -> str | None:
    if ":" not in ticker:
        return None
    exchange, symbol = ticker.upper().split(":", 1)
    market = {"SSE": "1", "SZSE": "0", "BSE": "0", "HKEX": "116"}.get(exchange)
    return f"{market}.{symbol}" if market else None


def _eastmoney_ticker(market: str | int | None, code: str) -> str | None:
    code = str(code).strip()
    market = str(market).strip() if market is not None else ""
    if not code:
        return None

    if market == "1":
        return f"SSE:{code}"
    if market == "116":
        return f"HKEX:{code.zfill(5)}"
    if market == "0":
        exchange = _infer_cn_exchange(code)
        return f"{exchange}:{code}" if exchange else None

    exchange = _infer_cn_exchange(code)
    return f"{exchange}:{code}" if exchange else None


def _eastmoney_asset_type(item: dict) -> str:
    classify = str(item.get("Classify") or "").lower()
    security_type_name = str(item.get("SecurityTypeName") or "").lower()

    if "index" in classify or "指数" in security_type_name:
        return "index"
    if "fund" in classify or "基金" in security_type_name or "etf" in classify:
        return "etf"
    return "stock"


def _eastmoney_company_code(ticker: str) -> str | None:
    if ":" not in ticker:
        return None
    exchange, symbol = ticker.upper().split(":", 1)
    if exchange == "SZSE":
        return f"SZ{symbol}"
    if exchange == "SSE":
        return f"SH{symbol}"
    return None


class EastMoneySearchProvider:
    source = "eastmoney_search"

    def search(self, query: str, limit: int = 20, timeout: float = 1.2) -> list[RealtimeSearchResult]:
        search_term = query.strip()
        if not search_term:
            return []

        try:
            response = requests.get(
                "https://searchapi.eastmoney.com/api/suggest/get",
                params={
                    "input": search_term,
                    "type": "14",
                    "token": "44c9d251add88e27b65ed86506f6e5da",
                    "count": str(limit),
                },
                timeout=timeout,
                headers={"User-Agent": "HiStock/0.1"},
            )
            response.raise_for_status()
            items = (
                response.json()
                .get("QuotationCodeTable", {})
                .get("Data", [])
            )
        except Exception as exc:
            logger.debug("EastMoney search failed for {}: {}", search_term, exc)
            return []

        results: list[RealtimeSearchResult] = []
        seen: set[str] = set()
        for item in items:
            if not isinstance(item, dict):
                continue

            code = str(item.get("Code") or item.get("UnifiedCode") or "").strip()
            ticker = _eastmoney_ticker(item.get("MktNum"), code)
            if not ticker or ticker in seen:
                continue

            exchange, symbol = ticker.split(":", 1)
            name = str(item.get("Name") or code).strip() or ticker
            results.append(
                RealtimeSearchResult(
                    ticker=ticker,
                    symbol=symbol,
                    name=name,
                    asset_type=_eastmoney_asset_type(item),
                    exchange=exchange,
                    country="HK" if exchange == "HKEX" else "CN",
                    source=self.source,
                )
            )
            seen.add(ticker)

            if len(results) >= limit:
                break

        return results


class EastMoneyClassificationProvider:
    source = "eastmoney_classification"

    def get_classification(
        self,
        ticker: str,
        timeout: float = 4.0,
    ) -> AssetClassification | None:
        code = _eastmoney_company_code(ticker)
        if not code:
            return None

        try:
            company = requests.get(
                "https://emweb.securities.eastmoney.com/PC_HSF10/CompanySurvey/PageAjax",
                params={"code": code},
                timeout=timeout,
                headers={
                    "User-Agent": "Mozilla/5.0 HiStock/0.1",
                    "Referer": "https://data.eastmoney.com/",
                },
            )
            company.raise_for_status()
            company_data = company.json().get("jbzl") or []

            concept = requests.get(
                "https://emweb.securities.eastmoney.com/PC_HSF10/CoreConception/PageAjax",
                params={"code": code},
                timeout=timeout,
                headers={
                    "User-Agent": "Mozilla/5.0 HiStock/0.1",
                    "Referer": "https://data.eastmoney.com/",
                },
            )
            concept.raise_for_status()
            concept_data = concept.json().get("ssbk") or []
        except Exception as exc:
            logger.debug("EastMoney classification failed for {}: {}", ticker, exc)
            return None

        company_row = company_data[0] if company_data else {}
        concept_rows = [row for row in concept_data if isinstance(row, dict)]
        concept_names = [str(row.get("BOARD_NAME") or "").strip() for row in concept_rows]
        concept_names = [name for name in concept_names if name]

        sector = None
        industry = None
        business_summary = None

        em2016 = str(company_row.get("EM2016") or "").strip()
        industry_csrc1 = str(company_row.get("INDUSTRYCSRC1") or "").strip()
        org_profile = str(company_row.get("ORG_PROFILE") or "").strip()

        if em2016:
            sector = em2016.split("-", 1)[-1]
        if industry_csrc1:
            industry = industry_csrc1
        if org_profile:
            business_summary = org_profile

        if not sector and concept_names:
            sector = concept_names[0]
        if not industry and len(concept_names) > 1:
            industry = concept_names[1]

        return AssetClassification(
            ticker=ticker.upper(),
            sector=sector,
            industry=industry,
            business_summary=business_summary,
            source=self.source,
        )


class TencentQuoteProvider:
    source = "tencent_quote"

    def get_quote(self, ticker: str, timeout: float = 2.5) -> RealtimeQuote | None:
        symbol = _tencent_symbol(ticker)
        if not symbol:
            return None

        try:
            response = requests.get(
                "https://qt.gtimg.cn/q=" + symbol,
                timeout=timeout,
                headers={"User-Agent": "HiStock/0.1"},
            )
            response.raise_for_status()
            text = response.content.decode("gb18030", errors="ignore")
        except Exception as exc:
            logger.debug("Tencent quote failed for {}: {}", ticker, exc)
            return None

        match = re.search(r'="(.*)";?$', text.strip())
        if not match:
            return None
        fields = match.group(1).split("~")
        if len(fields) < 35:
            return None

        price = _to_decimal(fields[3])
        if price is None:
            return None

        timestamp = datetime.now()
        raw_time = fields[30] if len(fields) > 30 else ""
        if len(raw_time) >= 14 and raw_time[:14].isdigit():
            try:
                timestamp = datetime.strptime(raw_time[:14], "%Y%m%d%H%M%S")
            except ValueError:
                pass

        amount = None
        if len(fields) > 35 and "/" in fields[35]:
            parts = fields[35].split("/")
            if len(parts) >= 3:
                amount = _to_decimal(parts[2])

        return RealtimeQuote(
            ticker=ticker,
            symbol=fields[2] or ticker.split(":", 1)[-1],
            name=fields[1] or ticker,
            price=price,
            currency="HKD" if ticker.upper().startswith("HKEX:") else "CNY",
            timestamp=timestamp,
            open_price=_to_decimal(fields[5]),
            high_price=_to_decimal(fields[33]),
            low_price=_to_decimal(fields[34]),
            prev_close=_to_decimal(fields[4]),
            volume=_to_decimal(fields[36] if len(fields) > 36 else None),
            amount=amount,
            change=_to_decimal(fields[31] if len(fields) > 31 else None),
            change_percent=_to_decimal(fields[32] if len(fields) > 32 else None),
            turnover_rate=_to_decimal(fields[38] if len(fields) > 38 else None),
            volume_ratio=_to_decimal(fields[49] if len(fields) > 49 else None),
            pe_ratio=_to_decimal(fields[52] if len(fields) > 52 else None),
            pb_ratio=_to_decimal(fields[46] if len(fields) > 46 else None),
            amplitude=_to_decimal(fields[43] if len(fields) > 43 else None),
            market_cap=(_to_decimal(fields[45]) * Decimal("100000000"))
            if len(fields) > 45 and _to_decimal(fields[45]) is not None
            else None,
            circulating_market_cap=(_to_decimal(fields[44]) * Decimal("100000000"))
            if len(fields) > 44 and _to_decimal(fields[44]) is not None
            else None,
            source=self.source,
        )


class EastMoneyQuoteProvider:
    source = "eastmoney_quote"

    def get_quote(self, ticker: str, timeout: float = 2.5) -> RealtimeQuote | None:
        secid = _eastmoney_secid(ticker)
        if not secid:
            return None

        try:
            response = requests.get(
                "https://push2.eastmoney.com/api/qt/stock/get",
                params={
                    "secid": secid,
                    "fields": "f43,f44,f45,f46,f47,f48,f57,f58,f60,f86,f168,f169,f170,f171",
                },
                timeout=timeout,
                headers={"User-Agent": "HiStock/0.1"},
            )
            response.raise_for_status()
            data = response.json().get("data") or {}
        except Exception as exc:
            logger.debug("EastMoney quote failed for {}: {}", ticker, exc)
            return None

        price = _to_decimal(data.get("f43"), 100)
        if price is None:
            return None

        timestamp = datetime.now()
        raw_time = data.get("f86")
        if raw_time:
            try:
                timestamp = datetime.fromtimestamp(int(raw_time))
            except (TypeError, ValueError, OSError):
                pass

        return RealtimeQuote(
            ticker=ticker,
            symbol=str(data.get("f57") or ticker.split(":", 1)[-1]),
            name=str(data.get("f58") or ticker),
            price=price,
            currency="HKD" if ticker.upper().startswith("HKEX:") else "CNY",
            timestamp=timestamp,
            open_price=_to_decimal(data.get("f46"), 100),
            high_price=_to_decimal(data.get("f44"), 100),
            low_price=_to_decimal(data.get("f45"), 100),
            prev_close=_to_decimal(data.get("f60"), 100),
            volume=_to_decimal(data.get("f47")),
            amount=_to_decimal(data.get("f48")),
            change=_to_decimal(data.get("f169"), 100),
            change_percent=_to_decimal(data.get("f170"), 100),
            turnover_rate=_to_decimal(data.get("f168"), 100),
            amplitude=_to_decimal(data.get("f171"), 100),
            source=self.source,
        )


class EastMoneyHistoryProvider:
    source = "eastmoney_history"

    _KLINE_INTERVALS = {
        "1h": "60",
        "60m": "60",
        "1d": "101",
    }

    def get_historical_prices(
        self,
        ticker: str,
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d",
        timeout: float = 4.0,
    ) -> list[RealtimeHistoricalPrice]:
        secid = _eastmoney_secid(ticker)
        if not secid:
            return []

        normalized_interval = interval.lower()
        if normalized_interval == "1m":
            return self._get_trends(
                ticker=ticker,
                secid=secid,
                start_date=start_date,
                end_date=end_date,
                timeout=timeout,
            )

        klt = self._KLINE_INTERVALS.get(normalized_interval)
        if klt:
            return self._get_klines(
                ticker=ticker,
                secid=secid,
                start_date=start_date,
                end_date=end_date,
                klt=klt,
                timeout=timeout,
            )

        return []

    def _request(self, url: str, params: dict[str, str], timeout: float) -> dict:
        response = requests.get(
            url,
            params=params,
            timeout=timeout,
            headers={
                "User-Agent": "Mozilla/5.0 HiStock/0.1",
                "Referer": "https://quote.eastmoney.com/",
            },
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("rc") not in (0, "0"):
            return {}
        return payload.get("data") or {}

    def _get_trends(
        self,
        ticker: str,
        secid: str,
        start_date: datetime,
        end_date: datetime,
        timeout: float,
    ) -> list[RealtimeHistoricalPrice]:
        try:
            data = self._request(
                "https://push2his.eastmoney.com/api/qt/stock/trends2/get",
                {
                    "secid": secid,
                    "fields1": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13",
                    "fields2": "f51,f52,f53,f54,f55,f56,f57,f58",
                    "ndays": "5",
                    "iscr": "0",
                    "iscca": "0",
                },
                timeout,
            )
        except Exception as exc:
            logger.debug("EastMoney trends failed for {}: {}", ticker, exc)
            return []

        prices: list[RealtimeHistoricalPrice] = []
        for row in data.get("trends") or []:
            fields = str(row).split(",")
            if len(fields) < 7:
                continue
            try:
                timestamp = datetime.strptime(fields[0], "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            if timestamp < start_date.replace(tzinfo=None) or timestamp > end_date.replace(tzinfo=None):
                continue

            open_price = _to_decimal(fields[1])
            close_price = _to_decimal(fields[2])
            high_price = _to_decimal(fields[3])
            low_price = _to_decimal(fields[4])
            volume = _to_decimal(fields[5])
            price = close_price or open_price
            if price is None:
                continue

            prices.append(
                RealtimeHistoricalPrice(
                    ticker=ticker.upper(),
                    timestamp=timestamp,
                    price=price,
                    currency="HKD" if ticker.upper().startswith("HKEX:") else "CNY",
                    open_price=open_price,
                    high_price=high_price,
                    low_price=low_price,
                    close_price=close_price or price,
                    volume=volume,
                    source=f"{self.source}_1m",
                )
            )

        return prices

    def _get_klines(
        self,
        ticker: str,
        secid: str,
        start_date: datetime,
        end_date: datetime,
        klt: str,
        timeout: float,
    ) -> list[RealtimeHistoricalPrice]:
        try:
            data = self._request(
                "https://push2his.eastmoney.com/api/qt/stock/kline/get",
                {
                    "secid": secid,
                    "fields1": "f1,f2,f3,f4,f5,f6",
                    "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                    "klt": klt,
                    "fqt": "1",
                    "beg": start_date.strftime("%Y%m%d"),
                    "end": end_date.strftime("%Y%m%d"),
                    "ut": "fa5fd1943c7b386f172d6893dbfba10b",
                },
                timeout,
            )
        except Exception as exc:
            logger.debug("EastMoney kline failed for {} interval {}: {}", ticker, klt, exc)
            return []

        prices: list[RealtimeHistoricalPrice] = []
        date_format = "%Y-%m-%d" if klt == "101" else "%Y-%m-%d %H:%M"
        for row in data.get("klines") or []:
            fields = str(row).split(",")
            if len(fields) < 11:
                continue
            try:
                timestamp = datetime.strptime(fields[0], date_format)
            except ValueError:
                continue
            if timestamp < start_date.replace(tzinfo=None) or timestamp > end_date.replace(tzinfo=None):
                continue

            open_price = _to_decimal(fields[1])
            close_price = _to_decimal(fields[2])
            high_price = _to_decimal(fields[3])
            low_price = _to_decimal(fields[4])
            volume = _to_decimal(fields[5])
            change_percent = _to_decimal(fields[8])
            change = _to_decimal(fields[9])
            price = close_price or open_price
            if price is None:
                continue

            prices.append(
                RealtimeHistoricalPrice(
                    ticker=ticker.upper(),
                    timestamp=timestamp,
                    price=price,
                    currency="HKD" if ticker.upper().startswith("HKEX:") else "CNY",
                    open_price=open_price,
                    high_price=high_price,
                    low_price=low_price,
                    close_price=close_price or price,
                    volume=volume,
                    change=change,
                    change_percent=change_percent,
                    source=f"{self.source}_{klt}",
                )
            )

        return prices


class TencentHistoryProvider:
    source = "tencent_history"

    def get_historical_prices(
        self,
        ticker: str,
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d",
        timeout: float = 4.0,
    ) -> list[RealtimeHistoricalPrice]:
        symbol = _tencent_symbol(ticker)
        if not symbol:
            return []

        normalized_interval = interval.lower()
        if normalized_interval == "1m":
            return self._get_intraday(
                ticker=ticker,
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                timeout=timeout,
            )

        if normalized_interval in {"1h", "60m", "1d"}:
            days = max((end_date.date() - start_date.date()).days + 5, 30)
            return self._get_daily(
                ticker=ticker,
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                days=days,
                timeout=timeout,
            )

        return []

    def _get_daily(
        self,
        ticker: str,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        days: int,
        timeout: float,
    ) -> list[RealtimeHistoricalPrice]:
        try:
            response = requests.get(
                "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",
                params={"param": f"{symbol},day,,,{days},qfq"},
                timeout=timeout,
                headers={"User-Agent": "Mozilla/5.0 HiStock/0.1"},
            )
            response.raise_for_status()
            data = response.json().get("data", {}).get(symbol, {})
        except Exception as exc:
            logger.debug("Tencent daily history failed for {}: {}", ticker, exc)
            return []

        rows = data.get("qfqday") or data.get("day") or []
        prices: list[RealtimeHistoricalPrice] = []
        for row in rows:
            if len(row) < 6:
                continue
            try:
                timestamp = datetime.strptime(str(row[0]), "%Y-%m-%d")
            except ValueError:
                continue
            if timestamp < start_date.replace(tzinfo=None) or timestamp > end_date.replace(tzinfo=None):
                continue

            open_price = _to_decimal(row[1])
            close_price = _to_decimal(row[2])
            high_price = _to_decimal(row[3])
            low_price = _to_decimal(row[4])
            volume = _to_decimal(row[5])
            price = close_price or open_price
            if price is None:
                continue

            prices.append(
                RealtimeHistoricalPrice(
                    ticker=ticker.upper(),
                    timestamp=timestamp,
                    price=price,
                    currency="HKD" if ticker.upper().startswith("HKEX:") else "CNY",
                    open_price=open_price,
                    high_price=high_price,
                    low_price=low_price,
                    close_price=close_price or price,
                    volume=volume,
                    source=f"{self.source}_day",
                )
            )

        return prices

    def _get_intraday(
        self,
        ticker: str,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        timeout: float,
    ) -> list[RealtimeHistoricalPrice]:
        try:
            response = requests.get(
                "https://web.ifzq.gtimg.cn/appstock/app/day/query",
                params={"code": symbol, "limit": "1"},
                timeout=timeout,
                headers={"User-Agent": "Mozilla/5.0 HiStock/0.1"},
            )
            response.raise_for_status()
            payload = response.json().get("data", {}).get(symbol, {})
        except Exception as exc:
            logger.debug("Tencent intraday history failed for {}: {}", ticker, exc)
            return []

        prices: list[RealtimeHistoricalPrice] = []
        for day_item in payload.get("data") or []:
            raw_date = str(day_item.get("date") or "")
            if len(raw_date) != 8 or not raw_date.isdigit():
                continue
            for raw_point in day_item.get("data") or []:
                fields = str(raw_point).split()
                if len(fields) < 2:
                    continue
                raw_time = fields[0].zfill(4)
                try:
                    timestamp = datetime.strptime(
                        f"{raw_date} {raw_time}",
                        "%Y%m%d %H%M",
                    )
                except ValueError:
                    continue
                if timestamp < start_date.replace(tzinfo=None) or timestamp > end_date.replace(tzinfo=None):
                    continue

                price = _to_decimal(fields[1])
                if price is None:
                    continue
                volume = _to_decimal(fields[2]) if len(fields) > 2 else None

                prices.append(
                    RealtimeHistoricalPrice(
                        ticker=ticker.upper(),
                        timestamp=timestamp,
                        price=price,
                        currency="HKD" if ticker.upper().startswith("HKEX:") else "CNY",
                        open_price=price,
                        high_price=price,
                        low_price=price,
                        close_price=price,
                        volume=volume,
                        source=f"{self.source}_1m",
                    )
                )

        return prices


class RealtimeQuoteService:
    def __init__(
        self,
        providers: Iterable[object] | None = None,
        search_providers: Iterable[object] | None = None,
        history_providers: Iterable[object] | None = None,
    ):
        self.providers = list(providers) if providers else [
            TencentQuoteProvider(),
            EastMoneyQuoteProvider(),
        ]
        self.search_providers = list(search_providers) if search_providers else [
            EastMoneySearchProvider(),
        ]
        self.classification_providers = [
            EastMoneyClassificationProvider(),
        ]
        self.history_providers = list(history_providers) if history_providers else [
            TencentHistoryProvider(),
            EastMoneyHistoryProvider(),
        ]

    def get_quote(self, ticker_or_symbol: str) -> RealtimeQuote | None:
        ticker = normalize_ticker(ticker_or_symbol)
        if not ticker:
            return None
        for provider in self.providers:
            quote = provider.get_quote(ticker)
            if quote:
                return quote
        return None

    def search(self, query: str, limit: int = 20) -> list[RealtimeSearchResult]:
        results: list[RealtimeSearchResult] = []
        seen: set[str] = set()
        for provider in self.search_providers:
            search = getattr(provider, "search", None)
            if search is None:
                continue
            for result in search(query, limit=limit):
                if result.ticker in seen:
                    continue
                results.append(result)
                seen.add(result.ticker)
                if len(results) >= limit:
                    return results
        return results

    def get_historical_prices(
        self,
        ticker_or_symbol: str,
        start_date: datetime,
        end_date: datetime,
        interval: str = "1d",
    ) -> list[RealtimeHistoricalPrice]:
        ticker = normalize_ticker(ticker_or_symbol)
        if not ticker:
            return []
        for provider in self.history_providers:
            get_history = getattr(provider, "get_historical_prices", None)
            if get_history is None:
                continue
            prices = get_history(ticker, start_date, end_date, interval)
            if prices:
                return prices
        return []

    def get_classification(self, ticker_or_symbol: str) -> AssetClassification | None:
        ticker = normalize_ticker(ticker_or_symbol)
        if not ticker:
            return None
        for provider in self.classification_providers:
            get_classification = getattr(provider, "get_classification", None)
            if get_classification is None:
                continue
            classification = get_classification(ticker)
            if classification:
                return classification
        return None


_realtime_quote_service: RealtimeQuoteService | None = None


def get_realtime_quote_service() -> RealtimeQuoteService:
    global _realtime_quote_service
    if _realtime_quote_service is None:
        _realtime_quote_service = RealtimeQuoteService()
    return _realtime_quote_service

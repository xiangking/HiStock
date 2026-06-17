"""Symbol conversion helpers for the local TDX market database."""

from __future__ import annotations

from enum import Enum


class TdxAssetClass(str, Enum):
    STOCK = "stock"
    BSTOCK = "bstock"
    INDEX = "index"
    ETF = "etf"
    BLOCK = "block"
    UNKNOWN = "unknown"


_EXCHANGE_TO_TDX_PREFIX = {
    "SSE": "sh",
    "SZSE": "sz",
    "BSE": "bj",
}

_TDX_PREFIX_TO_EXCHANGE = {value: key for key, value in _EXCHANGE_TO_TDX_PREFIX.items()}


def internal_to_tdx_symbol(ticker: str) -> str:
    """Convert HiStock ticker format to TDX symbol, e.g. SSE:600000 -> sh600000."""
    if ":" not in ticker:
        normalized = ticker.strip().lower()
        if len(normalized) == 8 and normalized[:2] in _TDX_PREFIX_TO_EXCHANGE:
            return normalized
        raise ValueError(f"Invalid HiStock ticker: {ticker}")

    exchange, symbol = ticker.strip().upper().split(":", 1)
    prefix = _EXCHANGE_TO_TDX_PREFIX.get(exchange)
    if not prefix or not symbol:
        raise ValueError(f"Unsupported HiStock ticker for TDX: {ticker}")
    return f"{prefix}{symbol}"


def tdx_to_internal_ticker(symbol: str) -> str:
    """Convert TDX symbol to HiStock ticker, e.g. sh600000 -> SSE:600000."""
    normalized = symbol.strip().lower()
    if len(normalized) < 3:
        raise ValueError(f"Invalid TDX symbol: {symbol}")

    prefix = normalized[:2]
    exchange = _TDX_PREFIX_TO_EXCHANGE.get(prefix)
    if not exchange:
        raise ValueError(f"Unsupported TDX market prefix: {symbol}")
    return f"{exchange}:{normalized[2:].upper()}"


def classify_tdx_symbol(symbol: str) -> TdxAssetClass:
    """Classify a TDX symbol using common A-share, index, ETF and block prefixes."""
    normalized = symbol.strip().lower()
    if len(normalized) < 3:
        return TdxAssetClass.UNKNOWN

    market = normalized[:2]
    code = normalized[2:]

    rules = [
        ("sh", ("600", "601", "603", "605", "688", "689"), TdxAssetClass.STOCK),
        ("sh", ("900",), TdxAssetClass.BSTOCK),
        ("sh", ("000",), TdxAssetClass.INDEX),
        ("sh", ("880", "881"), TdxAssetClass.BLOCK),
        ("sh", ("50", "51", "52", "53", "56", "58"), TdxAssetClass.ETF),
        ("sz", ("000", "001", "002", "003", "300", "301", "302"), TdxAssetClass.STOCK),
        ("sz", ("20",), TdxAssetClass.BSTOCK),
        ("sz", ("399",), TdxAssetClass.INDEX),
        ("sz", ("15", "16", "18"), TdxAssetClass.ETF),
        ("bj", ("43", "83", "87", "88", "920"), TdxAssetClass.STOCK),
        ("bj", ("899",), TdxAssetClass.INDEX),
    ]

    best_prefix = ""
    best_class = TdxAssetClass.UNKNOWN
    for rule_market, prefixes, asset_class in rules:
        if rule_market != market:
            continue
        for prefix in prefixes:
            if code.startswith(prefix) and len(prefix) > len(best_prefix):
                best_prefix = prefix
                best_class = asset_class
    return best_class


def price_scale_for_tdx_symbol(symbol: str) -> float:
    """Return the raw TDX integer price scale for a symbol."""
    asset_class = classify_tdx_symbol(symbol)
    normalized = symbol.strip().lower()
    if asset_class == TdxAssetClass.ETF:
        return 1000.0
    if normalized.startswith("sh900") or normalized.startswith("sz20"):
        return 1000.0
    return 100.0

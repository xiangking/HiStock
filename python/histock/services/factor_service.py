import logging
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Set

import numpy as np
import pandas as pd
import talib

try:
    import akshare as ak
except ImportError:
    ak = None

from histock.market.service import get_local_market_data_service
from histock.market.symbols import internal_to_tdx_symbol, tdx_to_internal_ticker
from histock.utils.safe_eval import SafeEvaluator

logger = logging.getLogger(__name__)

# Supported intervals for factor calculation
IntervalType = Literal["daily", "1", "5", "15", "30", "60"]

# Suffix to interval mapping
SUFFIX_TO_INTERVAL: Dict[str, IntervalType] = {
    "_1M": "1",
    "_5M": "5",
    "_15M": "15",
    "_30M": "30",
    "_60M": "60",
    "_1D": "daily",
}

# Reverse mapping: interval to suffix
INTERVAL_TO_SUFFIX: Dict[IntervalType, str] = {v: k for k, v in SUFFIX_TO_INTERVAL.items()}

# Base variable names (without suffix)
BASE_VARIABLES = ["OPEN", "HIGH", "LOW", "CLOSE", "PRICE", "VOLUME", "TURNOVER", "AMPLITUDE", "TURNOVER_RATE", "CHANGE_PCT", "PE", "PB", "MARKET_CAP", "CIRCULATING_CAP", "ROE", "REVENUE_GROWTH", "PROFIT_GROWTH", "DEBT_RATIO", "CURRENT_RATIO"]

# Available factor variables and their descriptions
FACTOR_VARIABLES = {
    # Daily analysis (日线分析)
    "CLOSE": "收盘价 (日线，每日收盘后计算)",
    # Intraday trading (日内交易)
    "PRICE": "当前价 (日内，盘中实时价格)",
    # Common variables
    "OPEN": "开盘价",
    "HIGH": "最高价",
    "LOW": "最低价",
    "VOLUME": "成交量",
    "TURNOVER": "成交额",
    "AMPLITUDE": "振幅 (%)",
    "TURNOVER_RATE": "换手率 (%, 仅日线)",
    "CHANGE_PCT": "涨跌幅 (%)",
    # Fundamental (基本面)
    "PE": "市盈率 (动态PE-TTM)",
    "PB": "市净率",
    "MARKET_CAP": "总市值 (亿元)",
    "CIRCULATING_CAP": "流通市值 (亿元)",
    # Growth (成长)
    "ROE": "净资产收益率 (%)",
    "REVENUE_GROWTH": "主营业务收入增长率 (%)",
    "PROFIT_GROWTH": "净利润增长率 (%)",
    # Quality (质量)
    "DEBT_RATIO": "资产负债率 (%)",
    "CURRENT_RATIO": "流动比率",
}

# Available intervals with descriptions
FACTOR_INTERVALS = {
    "daily": "Daily bars (日线)",
    "60": "60-minute bars (60分钟)",
    "30": "30-minute bars (30分钟)",
    "15": "15-minute bars (15分钟)",
    "5": "5-minute bars (5分钟)",
    "1": "1-minute bars (1分钟)",
}

# Multi-timeframe suffix documentation
VARIABLE_SUFFIXES = {
    "_1M": "1-minute data (Previous 1m if coarser than current)",
    "_5M": "5-minute data (Previous 5m if coarser than current)",
    "_15M": "15-minute data (Previous 15m if coarser than current)",
    "_30M": "30-minute data (Previous 30m if coarser than current)",
    "_60M": "60-minute data (Previous 60m if coarser than current)",
    "_1D": "Daily data (Previous Day if current is intraday)",
}


class FactorService:
    def __init__(self):
        # Data cache: {(symbol, interval): DataFrame}
        self._data_cache: Dict[tuple, pd.DataFrame] = {}
        # Cache timestamp for TTL
        self._cache_timestamp = datetime.now()
        
        # Fundamental Caches
        self._market_snapshot: Optional[pd.DataFrame] = None
        self._snapshot_timestamp: Optional[datetime] = None
        self._financial_cache: Dict[str, tuple[datetime, Dict[str, float]]] = {} # symbol -> (timestamp, data)

    def _akshare_fallback_enabled(self) -> bool:
        return os.getenv("HISTOCK_ENABLE_AKSHARE_FALLBACK", "").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

    def _normalize_to_internal_ticker(self, symbol: str) -> Optional[str]:
        raw = symbol.strip()
        if not raw:
            return None

        if ":" in raw:
            try:
                internal_to_tdx_symbol(raw)
                return raw.upper()
            except ValueError:
                return None

        lowered = raw.lower()
        if len(lowered) == 8 and lowered[:2] in {"sh", "sz", "bj"}:
            try:
                return tdx_to_internal_ticker(lowered)
            except ValueError:
                return None

        code = raw
        exchange = ""
        if "." in raw:
            code, suffix = raw.split(".", 1)
            exchange = {
                "SH": "SSE",
                "SS": "SSE",
                "SZ": "SZSE",
                "BJ": "BSE",
            }.get(suffix.upper(), "")

        code = code.upper().replace("SH", "").replace("SZ", "").replace("BJ", "")
        if not (len(code) == 6 and code.isdigit()):
            return None

        if not exchange:
            if code.startswith(("5", "6", "9")):
                exchange = "SSE"
            elif code.startswith(("0", "1", "2", "3")):
                exchange = "SZSE"
            elif code.startswith(("4", "8")):
                exchange = "BSE"
            else:
                return None

        return f"{exchange}:{code}"

    def _fetch_local_daily_data(self, symbol: str) -> pd.DataFrame:
        internal_ticker = self._normalize_to_internal_ticker(symbol)
        if not internal_ticker:
            return pd.DataFrame()

        try:
            bars = get_local_market_data_service().get_historical_prices(
                internal_ticker
            )
        except Exception as e:
            logger.debug(f"Local daily data lookup failed for {symbol}: {e}")
            return pd.DataFrame()

        if not bars:
            return pd.DataFrame()

        df = pd.DataFrame(
            [
                {
                    "date": bar.date,
                    "open": bar.open,
                    "close": bar.close,
                    "high": bar.high,
                    "low": bar.low,
                    "volume": bar.volume,
                    "turnover": bar.amount,
                }
                for bar in bars
            ]
        )
        df["date"] = pd.to_datetime(df["date"])
        df.set_index("date", inplace=True)
        df.sort_index(inplace=True)

        close = df["close"].replace(0, np.nan)
        df["amplitude"] = ((df["high"] - df["low"]) / close) * 100
        df["change_pct"] = df["close"].pct_change() * 100
        df["turnover_rate"] = np.nan
        return df

    def clear_cache(self):
        """Manually clear all data caches."""
        self._data_cache.clear()
        self._market_snapshot = None
        self._financial_cache.clear()
        self._cache_timestamp = datetime.now()
        logger.info("FactorService cache cleared.")

    def _check_cache_expiry(self, ttl_seconds: int = 300):
        """Clear cache if older than TTL."""
        if (datetime.now() - self._cache_timestamp).total_seconds() > ttl_seconds:
            logger.info("Cache expired, clearing...")
            self.clear_cache()
            self._cache_timestamp = datetime.now()

    def _get_interval_minutes(self, interval: IntervalType) -> int:
        """Get duration in minutes for interval comparison."""
        mapping = {
            "1": 1,
            "5": 5,
            "15": 15,
            "30": 30,
            "60": 60,
            "daily": 240,  # Treat daily as 4 hours (trading session) or just > 60
        }
        return mapping.get(interval, 0)

    def get_available_variables(self) -> Dict[str, str]:
        """Return all available factor variables and their descriptions."""
        return FACTOR_VARIABLES.copy()

    def get_available_intervals(self) -> Dict[str, str]:
        """Return all available intervals and their descriptions."""
        return FACTOR_INTERVALS.copy()

    def get_variable_suffixes(self) -> Dict[str, str]:
        """Return available variable suffixes for multi-timeframe access."""
        return VARIABLE_SUFFIXES.copy()

    def _parse_required_intervals(self, formula: str, default_interval: IntervalType) -> Set[IntervalType]:
        """
        Parse formula to find all required intervals based on variable suffixes.
        
        Args:
            formula: The factor formula string
            default_interval: Default interval for variables without suffix
            
        Returns:
            Set of intervals needed for this formula
        """
        intervals = {default_interval}
        
        # Find all suffixed variables like CLOSE_5M, VOLUME_1D, etc.
        for suffix, interval in SUFFIX_TO_INTERVAL.items():
            # Pattern: any base variable followed by this suffix
            pattern = r'\b(' + '|'.join(BASE_VARIABLES) + r')' + re.escape(suffix) + r'\b'
            if re.search(pattern, formula):
                intervals.add(interval)
        
        return intervals

    def _generate_mock_data(self, periods: int = 100) -> pd.DataFrame:
        """Generate synthetic OHLCV data for testing."""
        dates = pd.date_range(end=pd.Timestamp.now(), periods=periods, freq="D")
        data = []
        price = 100.0
        for _ in range(periods):
            change = np.random.uniform(-0.05, 0.05)
            price = price * (1 + change)
            high = price * (1 + np.random.uniform(0, 0.02))
            low = price * (1 - np.random.uniform(0, 0.02))
            open_p = price * (1 + np.random.uniform(-0.01, 0.01))
            volume = np.random.randint(1000, 100000)
            turnover = volume * price
            amplitude = ((high - low) / price) * 100
            turnover_rate = np.random.uniform(0.1, 5.0)
            change_pct = change * 100
            data.append([open_p, price, high, low, volume, turnover, amplitude, turnover_rate, change_pct])

        df = pd.DataFrame(
            data,
            columns=["open", "close", "high", "low", "volume", "turnover", "amplitude", "turnover_rate", "change_pct"],
            index=dates,
        )
        return df

    def _fetch_data(
        self, symbol: str, interval: IntervalType = "daily", adjust: str = "qfq"
    ) -> pd.DataFrame:
        """
        Fetch stock data with caching.

        Daily A-share bars come from the local TDX/DuckDB store by default.
        AKShare is only used as an explicit fallback when
        HISTOCK_ENABLE_AKSHARE_FALLBACK=true.
        """
        cache_key = (symbol.upper(), interval)
        if cache_key in self._data_cache:
            return self._data_cache[cache_key]

        if symbol.upper() == "MOCK":
            df = self._generate_mock_data()
            self._data_cache[cache_key] = df
            return df

        if interval == "daily":
            df = self._fetch_local_daily_data(symbol)
            if not df.empty:
                self._data_cache[cache_key] = df
                return df
            logger.info("No local daily factor data found for %s", symbol)

        if not self._akshare_fallback_enabled():
            logger.debug(
                "Skipping AKShare factor fallback for %s interval=%s. Set "
                "HISTOCK_ENABLE_AKSHARE_FALLBACK=true to enable it.",
                symbol,
                interval,
            )
            return pd.DataFrame()

        if ak is None:
            logger.warning("AKShare fallback requested but akshare is not installed")
            return pd.DataFrame()

        try:
            code = symbol.split(".")[0]

            if interval == "daily":
                df = ak.stock_zh_a_hist(symbol=code, period="daily", adjust=adjust)
                if df.empty:
                    logger.warning(f"No daily data returned for {symbol}")
                    return pd.DataFrame()

                df.rename(
                    columns={
                        "日期": "date",
                        "开盘": "open",
                        "收盘": "close",
                        "最高": "high",
                        "最低": "low",
                        "成交量": "volume",
                        "成交额": "turnover",
                        "振幅": "amplitude",
                        "换手率": "turnover_rate",
                        "涨跌幅": "change_pct",
                    },
                    inplace=True,
                )
                df["date"] = pd.to_datetime(df["date"])
                df.set_index("date", inplace=True)
            else:
                df = ak.stock_zh_a_hist_min_em(symbol=code, period=interval, adjust=adjust)
                if df.empty:
                    logger.warning(f"No {interval}m data returned for {symbol}")
                    return pd.DataFrame()

                df.rename(
                    columns={
                        "时间": "datetime",
                        "开盘": "open",
                        "收盘": "close",
                        "最高": "high",
                        "最低": "low",
                        "成交量": "volume",
                        "成交额": "turnover",
                    },
                    inplace=True,
                )
                df["datetime"] = pd.to_datetime(df["datetime"])
                df.set_index("datetime", inplace=True)

                if "amplitude" not in df.columns:
                    df["amplitude"] = ((df["high"] - df["low"]) / df["close"]) * 100
                if "change_pct" not in df.columns:
                    df["change_pct"] = df["close"].pct_change() * 100
                if "turnover_rate" not in df.columns:
                    df["turnover_rate"] = np.nan

            df.sort_index(inplace=True)

            for col in ["open", "close", "high", "low", "volume", "turnover", "amplitude", "turnover_rate", "change_pct"]:
                if col not in df.columns:
                    df[col] = np.nan

            self._data_cache[cache_key] = df
            return df

        except Exception as e:
            logger.error(f"Error fetching data for {symbol} (interval={interval}): {e}")
            return pd.DataFrame()

    def _get_market_snapshot(self) -> pd.DataFrame:
        """
        Get market snapshot (PE, PB, Market Cap) with 60s TTL.
        Fetches full market data once and caches it.
        """
        if not self._akshare_fallback_enabled() or ak is None:
            return pd.DataFrame()

        now = datetime.now()
        # Check if snapshot is valid (60s TTL)
        if self._market_snapshot is not None and self._snapshot_timestamp is not None:
             if (now - self._snapshot_timestamp).total_seconds() < 60:
                 return self._market_snapshot
        
        try:
             # Fetch fresh snapshot
             df = ak.stock_zh_a_spot_em()
             # Ensure unique by code, keep first (or sort by volume/market cap if duplicates exist?)
             # drop_duplicates by "代码"
             if not df.empty:
                 df = df.drop_duplicates(subset=["代码"])
             
             self._market_snapshot = df
             self._snapshot_timestamp = now
             return df
        except Exception as e:
             logger.error(f"Error fetching market snapshot: {e}")
             return pd.DataFrame()

    def _get_financial_indicator(self, symbol: str) -> Dict[str, float]:
        """
        Get financial indicators (ROE, Growth) with 1h TTL.
        Cached per symbol.
        """
        if not self._akshare_fallback_enabled() or ak is None:
            return {}

        now = datetime.now()
        # Check cache (1h = 3600s TTL)
        if symbol in self._financial_cache:
            ts, data = self._financial_cache[symbol]
            if (now - ts).total_seconds() < 3600:
                return data
        
        # Fetch fresh data
        data = {}
        try:
            code = symbol.split(".")[0]
            df_fin = ak.stock_financial_analysis_indicator(symbol=code, start_year="2023")
            
            def safe_float(val):
                try:
                    if val is None or val == "" or val == "-":
                        return np.nan
                    return float(val)
                except (ValueError, TypeError):
                    return np.nan

            if not df_fin.empty:
                latest = df_fin.iloc[0]
                data["roe"] = safe_float(latest.get("净资产收益率(%)"))
                data["revenue_growth"] = safe_float(latest.get("主营业务收入增长率(%)"))
                data["profit_growth"] = safe_float(latest.get("净利润增长率(%)"))
                data["debt_ratio"] = safe_float(latest.get("资产负债率(%)"))
                data["current_ratio"] = safe_float(latest.get("流动比率"))
            
            # Update cache
            self._financial_cache[symbol] = (now, data)
            return data
            
        except Exception as e:
            # On error, if we have old cache, maybe return it? Or just return empty.
            logger.warning(f"Error fetching financial indicators for {symbol}: {e}")
            return {}

    def _fetch_fundamental_data(self, symbol: str) -> Dict[str, float]:
        """
        Fetch fundamental data combining Market Snapshot (Valuation) and Financial Cache (Reports).
        """
        # Note: We rely on the specialized caches (_get_market_snapshot, _get_financial_indicator)
        # to handle TTLs correctly. Assembling the dict is cheap, so we skip the main _data_cache
        # to avoid masking the 60s snapshot TTL with the 5min global TTL.

        if symbol.upper() == "MOCK":
             # Mock data
             mock_data = {
                 "pe": 15.0, "pb": 1.5, "market_cap": 100.0, "circulating_cap": 80.0,
                 "roe": 12.0, "revenue_growth": 15.0, "profit_growth": 10.0,
                 "debt_ratio": 50.0, "current_ratio": 1.5
             }
             return mock_data

        fundamental = {}
        code = symbol.split(".")[0]

        # 1. Get Valuation from Market Snapshot
        df_spot = self._get_market_snapshot()
        if not df_spot.empty:
            row = df_spot[df_spot["代码"] == code]
            if not row.empty:
                row = row.iloc[0]
                def safe_float(val):
                    try:
                        return float(val) if val not in [None, "", "-"] else np.nan
                    except (TypeError, ValueError):
                        return np.nan
                
                fundamental["pe"] = safe_float(row.get("市盈率-动态"))
                fundamental["pb"] = safe_float(row.get("市净率"))
                fundamental["market_cap"] = safe_float(row.get("总市值")) / 1e8
                fundamental["circulating_cap"] = safe_float(row.get("流通市值")) / 1e8

        # 2. Get Financials from specialized cache
        fin_data = self._get_financial_indicator(symbol)
        fundamental.update(fin_data)

        return fundamental

    def _build_context(
        self, symbol: str, formula: str, default_interval: IntervalType
    ) -> Dict[str, Any]:
        """
        Build evaluation context with multi-timeframe variables.
        
        Creates variables like:
        - CLOSE (default interval)
        - CLOSE_5M (5-minute)
        - CLOSE_1D (daily)
        - PE, PB, MARKET_CAP (fundamental)
        """
        required_intervals = self._parse_required_intervals(formula, default_interval)
        
        # Fetch data for all required intervals
        data_by_interval: Dict[IntervalType, pd.DataFrame] = {}
        missing_intervals: List[str] = []
        for interval in required_intervals:
            df = self._fetch_data(symbol, interval)
            if not df.empty:
                data_by_interval[interval] = df
            else:
                missing_intervals.append(interval)
        
        if default_interval not in data_by_interval:
            # Check if this is a Pure Fundamental Formula (no price dependency)
            # If so, we can proceed with a dummy context + fundamental data
            # Use word start boundary (\b) but allow underscore suffix for variables like CLOSE_5M
            import re
            # Full list of price-dependent keywords including indicators and suffixed variables
            price_keywords = [
                "CLOSE", "OPEN", "HIGH", "LOW", "VOLUME", "TURNOVER", "AMOUNT", "VOL",
                "MA", "EMA", "RSI", "MACD", "KDJ", "BOLL",
                "PRICE", "TURNOVER_RATE", "AMPLITUDE", "CHANGE_PCT"  # Added missing keywords
            ]
            is_pure_fundamental = True
            upper_formula = formula.upper()
            for kw in price_keywords:
                # Use word start boundary but allow underscore/digit suffix
                # This matches: CLOSE, CLOSE_5M, MA(, etc. but not MARKET_CAP
                if re.search(rf'(?<![A-Z_]){kw}(?![A-Z])', upper_formula):
                    is_pure_fundamental = False
                    break
            
            if is_pure_fundamental:
                # Construct minimal context
                context = {}
                # Add fundamental data
                fund_data = self._fetch_fundamental_data(symbol)
                for k, v in fund_data.items():
                    context[k.upper()] = v
                    context[k.lower()] = v
                context["_is_pure_fundamental"] = True
                return context

            # Return dict with missing intervals info for better error message
            return {"_missing_default_interval": default_interval, "_missing_intervals": missing_intervals}
        
        context: Dict[str, Any] = {}
        
        # Add default interval variables (no suffix)
        df_default = data_by_interval[default_interval]
        for var in BASE_VARIABLES:
            col_name = var.lower()
            # PRICE is an alias for close (for intraday use)
            if var == "PRICE":
                col_name = "close"
            if col_name in df_default.columns:
                context[var] = df_default[col_name]
        
        # Add fundamental variables (scalar values, broadcasted to series)
        fundamental = self._fetch_fundamental_data(symbol)
        if fundamental:
            var_mapping = [
                ("PE", "pe"), ("PB", "pb"), ("MARKET_CAP", "market_cap"), ("CIRCULATING_CAP", "circulating_cap"),
                ("ROE", "roe"), ("REVENUE_GROWTH", "revenue_growth"), ("PROFIT_GROWTH", "profit_growth"),
                ("DEBT_RATIO", "debt_ratio"), ("CURRENT_RATIO", "current_ratio")
            ]
            for var, col in var_mapping:
                val = fundamental.get(col)
                if val is not None and not np.isnan(val):
                    # Create a constant series matching the index
                    # Add both upper and lowercase for consistency with pure fundamental path
                    series = pd.Series([val] * len(df_default), index=df_default.index)
                    context[var] = series
                    context[var.lower()] = series
        
        # Add suffixed variables for each interval
        default_rank = self._get_interval_minutes(default_interval)

        for suffix, interval in SUFFIX_TO_INTERVAL.items():
            if interval in data_by_interval:
                df = data_by_interval[interval]
                current_rank = self._get_interval_minutes(interval)
                
                # Check ranks: Coarser to Finer (e.g. Daily to Minute)
                if current_rank > default_rank:
                     # Standardize Daily timestamps to Market Close (15:00)
                     # This ensures 'ffill' works correctly:
                     # - Intraday (e.g. 09:30 - 14:59) sees T-1 Close (Correct)
                     # - Post-Close (e.g. 15:01) sees T Close (Correct)
                     
                     # IMPORTANT: Copy before modifying index to avoid polluting the cache!
                     df = df.copy()

                     if isinstance(df.index, pd.DatetimeIndex):
                          # Assuming daily data comes as 00:00:00
                          # Reset to midnight then add 15h
                          df.index = df.index.normalize() + pd.Timedelta(hours=15)
                     else:
                          # If it's not DatetimeIndex, try to convert
                          try:
                              df.index = pd.to_datetime(df.index).normalize() + pd.Timedelta(hours=15)
                          except (TypeError, ValueError):
                              pass
                     
                     # DO NOT manual shift(1). Precise timestamp alignment handles it.
                     pass

                # Reindex with forward fill
                # Use ffill to propagate last valid observation (standard alignment)
                for var in BASE_VARIABLES:
                    col_name = var.lower()
                    # PRICE is an alias for close
                    if var == "PRICE":
                        col_name = "close"
                    if col_name in df.columns:
                        # Align to default interval index using forward fill
                        if interval != default_interval:
                            aligned = df[col_name].reindex(df_default.index, method="ffill")
                            context[f"{var}{suffix}"] = aligned
                        else:
                            context[f"{var}{suffix}"] = df[col_name]
        
        # Add indicator functions
        def MA(series, timeperiod):
            return talib.SMA(series.astype(float), timeperiod)

        def RSI(series, timeperiod):
            return talib.RSI(series.astype(float), timeperiod)

        def MACD(series, fastperiod=12, slowperiod=26, signalperiod=9):
            slope, signal, hist = talib.MACD(series.astype(float), fastperiod, slowperiod, signalperiod)
            return slope

        def CROSS(series_a, series_b):
            prev_a = series_a.shift(1)
            prev_b = series_b.shift(1)
            return (prev_a <= prev_b) & (series_a > series_b)

        def EMA(series, timeperiod):
            return talib.EMA(series.astype(float), timeperiod)

        def BOLL(series, timeperiod=20, nbdevup=2, nbdevdn=2):
            upper, middle, lower = talib.BBANDS(series.astype(float), timeperiod, nbdevup, nbdevdn)
            return middle

        def KDJ(high, low, close, fastk_period=9, slowk_period=3, slowd_period=3):
            k, d = talib.STOCH(high.astype(float), low.astype(float), close.astype(float), fastk_period, slowk_period, 0, slowd_period, 0)
            return k

        def WR(high, low, close, timeperiod=14):
            return talib.WILLR(high.astype(float), low.astype(float), close.astype(float), timeperiod)

        def CCI(high, low, close, timeperiod=14):
            return talib.CCI(high.astype(float), low.astype(float), close.astype(float), timeperiod)

        context.update({
            "MA": MA, "SMA": MA, "EMA": EMA,
            "RSI": RSI, "MACD": MACD, "BOLL": BOLL, "CROSS": CROSS,
            "KDJ": KDJ, "WR": WR, "CCI": CCI,
            "df": df_default,
        })
        
        # Record missing intervals for diagnostic error messages
        if missing_intervals:
            context["_missing_intervals"] = missing_intervals
        
        return context

    def evaluate_formula(
        self,
        formula: str,
        symbol: str,
        interval: IntervalType = "daily",
        required_window: int = 60,
    ) -> Dict[str, Any]:
        """
        Evaluate a quantitative formula with multi-timeframe support.

        supports suffixed variables like CLOSE_5M, VOLUME_1D, etc.
        """
        # Check cache expiry instead of clearing every time
        self._check_cache_expiry()
        
        # Build context with multi-timeframe support
        context = self._build_context(symbol, formula, interval)
        
        if not context:
            return {
                "success": False,
                "error": "Failed to fetch data for the required intervals",
                "interval": interval,
            }
        
        # Check if default interval is missing (non-fundamental formula with no data)
        if "_missing_default_interval" in context:
            missing_default = context.get("_missing_default_interval")
            missing_all = context.get("_missing_intervals", [])
            return {
                "success": False,
                "error": f"Missing required data for default interval '{missing_default}'. Unable to fetch price/volume data. Missing intervals: {missing_all}",
                "interval": interval,
                "missing_intervals": missing_all,
            }
        
        # Check for missing intervals and provide diagnostic error
        missing = context.get("_missing_intervals", [])
        if missing:
            # Check if formula actually references missing intervals
            upper_formula = formula.upper()
            missing_used = []
            for m in missing:
                suffix = INTERVAL_TO_SUFFIX.get(m, "")
                if suffix and suffix in upper_formula:
                    missing_used.append(f"{m} ({suffix})")
            if missing_used:
                return {
                    "success": False,
                    "error": f"Missing required interval data: {', '.join(missing_used)}. Please ensure data for these periods is available.",
                    "interval": interval,
                    "missing_intervals": missing_used,
                }
        
        df = context.get("df")
        # Skip window check for pure fundamental factors (which might have no price data)
        if not context.get("_is_pure_fundamental") and (df is None or len(df) < required_window):
            return {
                "success": False,
                "error": f"Insufficient data: {len(df) if df is not None else 0} rows < required {required_window}",
                "interval": interval,
            }

        try:
            # Use SafeEvaluator instead of unsafe eval()
            result_series = SafeEvaluator().eval(formula, context)
            
            if isinstance(result_series, pd.Series):
                current_val = result_series.iloc[-1]
                is_signal = isinstance(current_val, (bool, np.bool_))

                if hasattr(current_val, "item"):
                    current_val = current_val.item()

                if pd.isna(current_val):
                    return {
                        "success": False,
                        "error": "Result is NaN (insufficient data for indicator calculation)",
                        "interval": interval,
                    }

                return {
                    "success": True,
                    "value": current_val,
                    "signal": bool(current_val) if is_signal else None,
                    "last_date": str(df.index[-1]),
                    "interval": interval,
                }
            else:
                # Scalar result (e.g. Fundamental Only)
                is_signal = isinstance(result_series, (bool, np.bool_))
                return {
                    "success": True, 
                    "value": result_series, 
                    "signal": bool(result_series) if is_signal else None, 
                    "interval": interval
                }

        except Exception as e:
            return {"success": False, "error": f"Evaluation error: {str(e)}", "interval": interval}



    def get_ticker_by_name(self, name: str) -> Optional[str]:
        """
        Search for stock ticker by name.
        """
        local_matches = get_local_market_data_service().search_symbols(name, limit=1)
        if local_matches:
            try:
                return tdx_to_internal_ticker(local_matches[0])
            except ValueError:
                return local_matches[0]

        if not self._akshare_fallback_enabled() or ak is None:
            return None

        try:
            # TODO: Cache this dataframe if called frequently
            df = ak.stock_info_a_code_name()
            if df.empty:
                return None
                
            # Filter by name containing the keyword
            result = df[df['name'].str.contains(name, na=False)]
            if not result.empty:
                return result.iloc[0]['code']
                
            return None
        except Exception as e:
            logger.error(f"Error searching ticker for {name}: {e}")
            return None

# Singleton
factor_service = FactorService()

from typing import Dict, Any, Literal, Optional
from histock.services.factor_service import factor_service, IntervalType

# System-defined factors with support for different intervals
FACTORS = {
    # Daily factors
    "ma_bull": {
        "formula": "CLOSE > MA(CLOSE, 20)", 
        "name": "MA Bull Trend", 
        "interval": "daily",
        "usage": "Identifies if the stock is trading above its short-term trend line.",
        "knowledge": "The 20-day Moving Average (MA20) is a commonly used indicator for short-term trends. Price above MA20 suggests buyers are in control and the short-term trend is upward.",
        "risk_tip": "Moving averages are lagging indicators. In a choppy, sideways market, price may fluctuate around the MA, generating false signals (whipsaws)."
    },
    "rsi_oversold": {
        "formula": "RSI(CLOSE, 14) < 30", 
        "name": "RSI Oversold", 
        "interval": "daily",
        "usage": "Detects potential rebound opportunities after a sharp price decline.",
        "knowledge": "Relative Strength Index (RSI) measures magnitude of recent price changes. Values below 30 typically indicate the asset is 'oversold' and may be due for a correction or mean reversion.",
        "risk_tip": "In strong downtrends, RSI can stay 'oversold' for extended periods. A low RSI is not a guaranteed buy signal; wait for signs of stabilization."
    },
    "ma_golden_cross": {
        "formula": "CROSS(MA(CLOSE, 5), MA(CLOSE, 10))", 
        "name": "MA Golden Cross", 
        "interval": "daily",
        "usage": "Signals a potential new uptrend initiation.",
        "knowledge": "A Golden Cross occurs when a short-term moving average (MA5) crosses above a longer-term one (MA10). It is interpreted as market sentiment shifting from bearish or neutral to bullish.",
        "risk_tip": "Golden Crosses often appear after the price has already risen significantly (lag). Always verify with volume or other indicators to confirm strength."
    },
    "vol_spike": {
        "formula": "VOLUME > MA(VOLUME, 20) * 2", 
        "name": "Volume Spike", 
        "interval": "daily",
        "usage": "Highlights unusual trading activity or institutional interest.",
        "knowledge": "Volume represents the fuel of price movement. A volume spike (2x higher than average) indicates strong participation and often precedes or validates a significant price move.",
        "risk_tip": "A volume spike during a price drop can indicate panic selling (capitulation). Context (price direction) is crucial for interpretation."
    },
    # Extended factors using new variables
    "high_turnover": {
        "formula": "TURNOVER_RATE > 5", 
        "name": "High Turnover", 
        "interval": "daily",
        "usage": "Screens for stocks with very high liquidity and attention.",
        "knowledge": "Turnover rate measures what percentage of shares changed hands. >5% is considered active; extremely high turnover often indicates hot money speculation or a major trend change.",
        "risk_tip": "excessively high turnover (>15-20%) can be a sign of a market top (churning) where smart money is distributing to retail investors."
    },
    "high_amplitude": {
        "formula": "AMPLITUDE > 5", 
        "name": "High Amplitude", 
        "interval": "daily",
        "usage": "Identifies volatile stocks suitable for day trading or aggressive strategies.",
        "knowledge": "Amplitude measures the intraday trading range (High-Low) relative to the previous close. High amplitude (>5%) means significant volatility and opportunity for profit (and loss).",
        "risk_tip": "High volatility implies high risk. Ensure stop-loss orders are in place, as prices can move against you rapidly."
    },
    "turnover_surge": {
        "formula": "TURNOVER > MA(TURNOVER, 20) * 2", 
        "name": "Turnover Surge", 
        "interval": "daily",
        "usage": "Similar to volume spike but adjusted for float; indicates fresh activity.",
        "knowledge": "A surge in turnover value compared to its 20-day average confirms that interest in the stock is drastically increasing relative to its recent history.",
        "risk_tip": "Like volume, interpret in context of price action. A surge at resistance could mean distribution; at support could mean accumulation."
    },
    # Intraday factors (60-minute)
    "intraday_breakout_60m": {
        "formula": "CLOSE > MA(CLOSE, 20)", 
        "name": "60m Breakout", 
        "interval": "60",
        "usage": "Captures momentum on the hourly chart for swing trading.",
        "knowledge": "Using hourly (60m) candles allows for earlier entry than daily charts. Price holding above the 20-hour MA indicates intraday bullish control.",
        "risk_tip": "Intraday signals are widespread and contain more 'noise'. Best used for timing entry for a stock that already has a favorable daily setup."
    },
}


def get_available_factors() -> Dict[str, Dict[str, Any]]:
    """Return all available predefined factors."""
    return FACTORS.copy()


def get_available_variables() -> Dict[str, str]:
    """Return all available factor variables and their descriptions."""
    return factor_service.get_available_variables()


def get_available_intervals() -> Dict[str, str]:
    """Return all available intervals and their descriptions."""
    return factor_service.get_available_intervals()


def check_factor_signal(
    symbol: str,
    factor_id: str,
    interval: Optional[IntervalType] = None,
) -> Dict[str, Any]:
    """
    Check a quantitative factor signal for a given stock.

    Args:
        symbol: The stock symbol (e.g., '000001.SZ').
        factor_id: The ID of the factor to check (e.g., 'ma_bull', 'rsi_oversold').
        interval: Optional interval override. If not provided, uses factor's default interval.

    Returns:
        Dict containing validation result, current value, and logic description.
    """
    if factor_id not in FACTORS:
        # Fallback: if Agent passes a raw formula as ID (advanced usage)
        if ">" in factor_id or "<" in factor_id:
            use_interval = interval or "daily"
            result = factor_service.evaluate_formula(factor_id, symbol, interval=use_interval)
            return {
                "factor_id": "custom",
                "symbol": symbol,
                "is_triggered": result.get("signal"),
                "current_value": result.get("value"),
                "description": f"Custom formula: {factor_id}",
                "interval": result.get("interval"),
                "last_date": result.get("last_date"),
                "error": result.get("error"),
            }
        return {"error": f"Factor ID '{factor_id}' not found."}

    factor_def = FACTORS[factor_id]
    # Use provided interval or factor's default interval
    use_interval = interval or factor_def.get("interval", "daily")
    result = factor_service.evaluate_formula(factor_def["formula"], symbol, interval=use_interval)

    return {
        "factor_id": factor_id,
        "symbol": symbol,
        "is_triggered": result.get("signal"),
        "current_value": result.get("value"),
        "threshold_value": "N/A",
        "description": factor_def['name'],
        "formula": factor_def['formula'],
        "knowledge": factor_def.get("knowledge"),
        "usage": factor_def.get("usage"),
        "risk_tip": factor_def.get("risk_tip"),
        "interval": result.get("interval"),
        "last_date": result.get("last_date"),
        "error": result.get("error"),
    }

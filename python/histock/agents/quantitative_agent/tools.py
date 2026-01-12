"""QuantitativeAnalysisAgent Tools.

Provides tools for factor evaluation, stock screening, and quantitative scoring.
"""

from typing import Any, Dict, List, Literal, Optional

from histock.services.factor_service import factor_service, IntervalType, FACTOR_VARIABLES
from histock.server.api.routers.factor import SYSTEM_FACTORS


def get_available_factors() -> str:
    """
    Get a list of all available system factors.
    
    Returns:
        Formatted factor list string containing factor ID, name, formula, and category.
    """
    result = []
    result.append("## Available Factors\n")
    
    # Group by category
    categories = {}
    for factor in SYSTEM_FACTORS:
        cat = factor.category
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(factor)
    
    for cat, factors in categories.items():
        result.append(f"### {cat}")
        for f in factors:
            result.append(f"- **{f.name}** (`{f.id}`): `{f.formula}` - {f.description}")
        result.append("")
    
    return "\n".join(result)


def get_available_variables() -> str:
    """
    Get a list of all available factor variables.
    
    Returns:
        Formatted variable list string containing variable name and description.
    """
    result = ["## Available Variables\n"]
    for var, desc in FACTOR_VARIABLES.items():
        result.append(f"- **{var}**: {desc}")
    return "\n".join(result)


def evaluate_factor(
    symbol: str,
    factor_id_or_formula: str,
    interval: str = "daily",
) -> Dict[str, Any]:
    """
    Evaluate a single factor's performance on a specified stock.
    
    Can use predefined factor IDs (e.g., 'low_pe', 'high_roe') or custom formulas (e.g., 'PE < 20').
    
    Args:
        symbol: Stock code, e.g., '600519' or '000001'
        factor_id_or_formula: Factor ID or custom formula
        interval: Time period, 'daily' or minute-level e.g., '5', '15', '60'
    
    Returns:
        Dictionary containing evaluation results:
        - factor: Factor name or formula
        - symbol: Stock code
        - is_triggered: Whether signal is triggered
        - value: Calculated value
        - description: Factor description
        - interval: Time period used
        - error: Error message (if any)
    """
    # Check if it's a system factor ID
    system_factor = None
    for f in SYSTEM_FACTORS:
        if f.id == factor_id_or_formula:
            system_factor = f
            break
    
    if system_factor:
        formula = system_factor.formula
        name = system_factor.name
        description = system_factor.description
    else:
        # Treat as custom formula
        formula = factor_id_or_formula
        name = "Custom Formula"
        description = f"Custom: {formula}"
    
    result = factor_service.evaluate_formula(formula, symbol, interval=interval)
    
    if result is None:
        from loguru import logger
        logger.error(f"Factor evaluation returned None for {symbol}, formula {formula}")
        return {
            "factor": name,
            "formula": formula,
            "symbol": symbol,
            "is_triggered": False,
            "value": None,
            "description": description,
            "interval": interval,
            "success": False,
            "error": "Internal error: factor evaluation returned no result",
        }

    return {
        "factor": name,
        "formula": formula,
        "symbol": symbol,
        "is_triggered": result.get("signal", False),
        "value": result.get("value"),
        "description": description,
        "interval": result.get("interval"),
        "last_date": result.get("last_date"),
        "success": result.get("success", False),
        "error": result.get("error"),
    }


def evaluate_multiple_factors(
    symbol: str,
    factor_ids: List[str],
    interval: str = "daily",
) -> Dict[str, Any]:
    """
    Evaluate multiple factors' performance on a specified stock.
    
    Args:
        symbol: Stock code
        factor_ids: List of factor IDs, e.g., ['low_pe', 'high_roe', 'low_debt']
        interval: Time period
    
    Returns:
        Dictionary containing all factor evaluation results.
    """
    results = []
    triggered_count = 0
    
    # Sequential execution to prevent factor_service race conditions
    # Caching in factor_service ensures performance
    for fid in factor_ids:
        try:
            result = evaluate_factor(symbol, fid, interval)
            if result:
                results.append(result)
                if result.get("is_triggered"):
                    triggered_count += 1
        except Exception as e:
            from loguru import logger
            logger.error(f"Error evaluating factor {fid}: {e}")
    
    return {
        "symbol": symbol,
        "total_factors": len(factor_ids),
        "triggered_count": triggered_count,
        "pass_rate": f"{triggered_count / len(factor_ids) * 100:.1f}%" if factor_ids else "0%",
        "factors": results,
    }


def get_stock_score(
    symbol: str,
    categories: Optional[List[str]] = None,
    category_weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Calculate comprehensive quantitative score for a stock.
    
    Uses professional percentile-based scoring with:
    - Factor weights
    - Industry normalization
    - Configurable dimension weights
    
    Args:
        symbol: Stock code
        categories: List of categories to evaluate, defaults to ['Value', 'Growth', 'Quality']
        category_weights: Optional dict of category weights, e.g. {"Value": 0.5, "Growth": 0.3, "Quality": 0.2}
    
    Returns:
        Dictionary containing dimension scores and overall rating.
    """
    from histock.services.scoring_engine import scoring_engine
    
    if categories is None:
        categories = ["Value", "Growth", "Quality"]
    
    # Calculate stock score using the scoring engine
    stock_score = scoring_engine.calculate_stock_score(
        symbol=symbol,
        factors=SYSTEM_FACTORS,
        categories=categories,
        category_weights=category_weights,
    )
    
    # Convert to dict format for API response
    category_scores = {}
    for cat_name, cat_score in stock_score.category_scores.items():
        factor_details = []
        for fs in cat_score.factors:
            factor_details.append({
                "factor_id": fs.factor_id,
                "raw_value": fs.raw_value,
                "percentile": round(fs.percentile_score, 1),
                "weight": fs.weight,
            })
        
        category_scores[cat_name] = {
            "score": round(cat_score.score, 1),
            "coverage": f"{cat_score.coverage * 100:.0f}%",
            "weight": round(stock_score.category_weights.get(cat_name, 0) * 100, 0),
            "factors": factor_details,
        }
    
    return {
        "symbol": symbol,
        "industry": stock_score.industry,
        "total_score": stock_score.total_score,
        "rating": stock_score.rating,
        "category_scores": category_scores,
        "category_weights": {k: round(v * 100, 0) for k, v in stock_score.category_weights.items()},
    }


def compare_stocks_on_factor(
    symbols: List[str],
    factor_id_or_formula: str,
    interval: str = "daily",
) -> Dict[str, Any]:
    """
    Compare the same factor's performance across multiple stocks.
    
    Args:
        symbols: List of stock codes, e.g., ['600519', '000001', '300502']
        factor_id_or_formula: Factor ID or custom formula
        interval: Time period
        
    Returns:
        Comparison list containing evaluation results for each stock.
    """
    results = []
    for symbol in symbols:
        res = evaluate_factor(symbol.strip(), factor_id_or_formula, interval)
        results.append({
            "symbol": res["symbol"],
            "triggered": res["is_triggered"],
            "value": res["value"],
            "error": res["error"]
        })
        
    return {
        "factor": factor_id_or_formula,
        "comparison": results
    }


def resolve_company_name(company_name: str) -> str:
    """
    Find the stock ticker code for a given company name.
    
    Args:
        company_name: The name of the company (e.g., "万兴科技", "Moutai")
        
    Returns:
        The stock ticker code (e.g., "300624", "600519") or an error message if not found.
    """
    ticker = factor_service.get_ticker_by_name(company_name)
    if ticker:
        return ticker
    return f"Could not find ticker for company: {company_name}"

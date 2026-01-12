"""
Professional Quantitative Scoring Engine

Implements percentile-based scoring with:
- Factor weights
- Industry normalization
- Configurable dimension weights
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import json
from loguru import logger


@dataclass
class FactorScore:
    """Single factor scoring result"""
    factor_id: str
    raw_value: Optional[float]
    percentile_score: float  # 0-100
    weighted_score: float
    weight: float
    direction: str


@dataclass
class CategoryScore:
    """Category/dimension scoring result"""
    category: str
    score: float  # 0-100 weighted average
    factors: List[FactorScore]
    coverage: float  # Ratio of valid factors


@dataclass
class StockScore:
    """Complete stock scoring result"""
    symbol: str
    industry: Optional[str]
    total_score: float
    rating: str
    category_scores: Dict[str, CategoryScore]
    category_weights: Dict[str, float]


class ScoringEngine:
    """
    Professional quantitative scoring engine.
    
    Features:
    - Percentile-based scoring within market or industry
    - Configurable factor weights
    - Configurable dimension/category weights
    - Daily benchmark caching
    """
    
    # Default category weights (can be overridden)
    DEFAULT_CATEGORY_WEIGHTS = {
        "Value": 0.35,
        "Growth": 0.35,
        "Quality": 0.30,
    }
    
    # Benchmark cache (in-memory, refreshed daily)
    _benchmark_cache: Dict[str, Dict[str, Any]] = {}
    _cache_date: Optional[str] = None
    
    def __init__(self, factor_service=None):
        """
        Initialize scoring engine.
        
        Args:
            factor_service: Optional factor service for evaluating formulas
        """
        self._factor_service = factor_service
        
    @property
    def factor_service(self):
        if self._factor_service is None:
            from histock.services.factor_service import factor_service
            self._factor_service = factor_service
        return self._factor_service
    
    def _get_industry(self, symbol: str) -> Optional[str]:
        """Get stock industry classification."""
        # Try to get industry from fundamental data
        try:
            fund_data = self.factor_service._fetch_fundamental_data(symbol)
            if fund_data and "industry" in fund_data:
                return fund_data["industry"]
        except Exception:
            pass
        return None
    
    def _get_benchmark_distribution(
        self, 
        factor_id: str, 
        industry: Optional[str] = None
    ) -> Optional[Dict[str, float]]:
        """
        Get benchmark distribution for a factor.
        
        Returns dict with percentile values:
        {"p10": 5.2, "p25": 8.1, "p50": 12.3, "p75": 18.5, "p90": 25.0}
        
        For now, uses reasonable static defaults. 
        In production, this would query market-wide or industry data.
        """
        # Check cache freshness
        today = datetime.now().strftime("%Y-%m-%d")
        if self._cache_date != today:
            self._benchmark_cache = {}
            self._cache_date = today
        
        cache_key = f"{factor_id}_{industry or 'market'}"
        if cache_key in self._benchmark_cache:
            return self._benchmark_cache[cache_key]
        
        # Default distributions based on factor type
        # These are reasonable A-share market estimates
        default_distributions = {
            "PE": {"p10": 8, "p25": 12, "p50": 20, "p75": 35, "p90": 60},
            "PB": {"p10": 0.8, "p25": 1.2, "p50": 2.0, "p75": 3.5, "p90": 6.0},
            "ROE": {"p10": 2, "p25": 6, "p50": 10, "p75": 15, "p90": 22},
            "REVENUE_GROWTH": {"p10": -15, "p25": 0, "p50": 10, "p75": 25, "p90": 50},
            "PROFIT_GROWTH": {"p10": -30, "p25": -5, "p50": 10, "p75": 30, "p90": 60},
            "DEBT_RATIO": {"p10": 20, "p25": 35, "p50": 50, "p75": 65, "p90": 80},
            "CURRENT_RATIO": {"p10": 0.8, "p25": 1.2, "p50": 1.8, "p75": 2.5, "p90": 4.0},
            "MARKET_CAP": {"p10": 30, "p25": 80, "p50": 200, "p75": 600, "p90": 2000},
        }
        
        dist = default_distributions.get(factor_id)
        if dist:
            self._benchmark_cache[cache_key] = dist
        return dist
    
    def _calculate_percentile(
        self, 
        value: float, 
        distribution: Dict[str, float]
    ) -> float:
        """
        Calculate percentile of value within distribution.
        
        Returns 0-100 percentile score.
        """
        p10, p25, p50, p75, p90 = (
            distribution["p10"],
            distribution["p25"],
            distribution["p50"],
            distribution["p75"],
            distribution["p90"],
        )
        
        # Linear interpolation between known percentiles
        if value <= p10:
            return 10 * (value / p10) if p10 != 0 else 5
        elif value <= p25:
            return 10 + 15 * (value - p10) / (p25 - p10) if p25 != p10 else 17.5
        elif value <= p50:
            return 25 + 25 * (value - p25) / (p50 - p25) if p50 != p25 else 37.5
        elif value <= p75:
            return 50 + 25 * (value - p50) / (p75 - p50) if p75 != p50 else 62.5
        elif value <= p90:
            return 75 + 15 * (value - p75) / (p90 - p75) if p90 != p75 else 82.5
        else:
            # Above 90th percentile - cap at 100
            return min(100, 90 + 10 * (value - p90) / (p90 - p75) if p90 != p75 else 95)
    
    def calculate_factor_score(
        self,
        factor,  # FactorDef
        symbol: str,
        industry: Optional[str] = None,
    ) -> Optional[FactorScore]:
        """
        Calculate score for a single factor.
        
        Returns FactorScore or None if evaluation fails.
        """
        # Get raw value using value_formula or the main formula
        value_formula = factor.value_formula or factor.formula
        
        try:
            result = self.factor_service.evaluate_formula(
                value_formula, 
                symbol, 
                interval="daily"
            )
            
            if not result.get("success"):
                return None
                
            raw_value = result.get("value")
            if raw_value is None:
                # For binary factors without value_formula, use signal
                signal = result.get("signal")
                if signal is not None:
                    # Binary: 100 if triggered, 0 if not
                    percentile = 100 if signal else 0
                    return FactorScore(
                        factor_id=factor.id,
                        raw_value=None,
                        percentile_score=percentile,
                        weighted_score=percentile * factor.weight,
                        weight=factor.weight,
                        direction=factor.direction,
                    )
                return None
            
            # Get benchmark distribution using value_formula (e.g. "PE") not factor.id (e.g. "low_pe")
            benchmark_key = factor.value_formula or factor.id
            dist = self._get_benchmark_distribution(benchmark_key, industry)
            if not dist:
                # No distribution available - fall back to binary
                signal = result.get("signal", False)
                percentile = 100 if signal else 0
            else:
                percentile = self._calculate_percentile(raw_value, dist)
                
                # Adjust for direction (negative = lower is better)
                if factor.direction == "negative":
                    percentile = 100 - percentile
            
            return FactorScore(
                factor_id=factor.id,
                raw_value=raw_value,
                percentile_score=percentile,
                weighted_score=percentile * factor.weight,
                weight=factor.weight,
                direction=factor.direction,
            )
            
        except Exception as e:
            logger.warning(f"Failed to calculate factor score for {factor.id}: {e}")
            return None
    
    def calculate_category_score(
        self,
        category: str,
        factors: List,  # List[FactorDef]
        symbol: str,
        industry: Optional[str] = None,
    ) -> CategoryScore:
        """
        Calculate weighted score for a category.
        """
        factor_scores = []
        total_weighted = 0.0
        total_weights = 0.0
        
        for factor in factors:
            score = self.calculate_factor_score(factor, symbol, industry)
            if score:
                factor_scores.append(score)
                total_weighted += score.weighted_score
                total_weights += score.weight
        
        category_score = total_weighted / total_weights if total_weights > 0 else 0
        coverage = len(factor_scores) / len(factors) if factors else 0
        
        return CategoryScore(
            category=category,
            score=category_score,
            factors=factor_scores,
            coverage=coverage,
        )
    
    def calculate_stock_score(
        self,
        symbol: str,
        factors: List,  # List[FactorDef]
        categories: Optional[List[str]] = None,
        category_weights: Optional[Dict[str, float]] = None,
    ) -> StockScore:
        """
        Calculate comprehensive stock score.
        
        Args:
            symbol: Stock code
            factors: List of factor definitions
            categories: Categories to evaluate (default: Value, Growth, Quality)
            category_weights: Custom weights per category (default: equal)
            
        Returns:
            StockScore with detailed breakdown
        """
        if categories is None:
            categories = ["Value", "Growth", "Quality"]
        
        if category_weights is None:
            category_weights = self.DEFAULT_CATEGORY_WEIGHTS
        
        # Normalize weights to sum to 1
        weight_sum = sum(category_weights.get(c, 1.0) for c in categories)
        normalized_weights = {
            c: category_weights.get(c, 1.0) / weight_sum 
            for c in categories
        }
        
        # Get industry for normalization
        industry = self._get_industry(symbol)
        
        # Calculate category scores
        category_scores = {}
        total_score = 0.0
        
        for category in categories:
            cat_factors = [f for f in factors if f.category == category]
            if not cat_factors:
                continue
            
            cat_score = self.calculate_category_score(
                category, cat_factors, symbol, industry
            )
            category_scores[category] = cat_score
            total_score += cat_score.score * normalized_weights.get(category, 0)
        
        # Determine rating
        rating = self._get_rating(total_score)
        
        return StockScore(
            symbol=symbol,
            industry=industry,
            total_score=round(total_score, 1),
            rating=rating,
            category_scores=category_scores,
            category_weights=normalized_weights,
        )
    
    def _get_rating(self, score: float) -> str:
        """Convert score to rating string."""
        if score >= 80:
            return "Excellent ⭐⭐⭐⭐⭐"
        elif score >= 65:
            return "Good ⭐⭐⭐⭐"
        elif score >= 50:
            return "Average ⭐⭐⭐"
        elif score >= 35:
            return "Below Average ⭐⭐"
        else:
            return "Poor ⭐"


# Global instance
scoring_engine = ScoringEngine()

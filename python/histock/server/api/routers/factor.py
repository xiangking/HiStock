import uuid
from loguru import logger
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional, Any
from sqlalchemy.orm import Session
from sqlalchemy import text
from histock.services.factor_service import factor_service
from histock.server.db.connection import get_db

factor_router = APIRouter(prefix="/factor", tags=["factor"])

class FactorEvaluateRequest(BaseModel):
    formula: str
    symbol: str
    interval: str = "daily"  # "daily", "1", "5", "15", "30", "60"
    required_window: int = 60

class FactorEvaluateResponse(BaseModel):
    success: bool
    value: Optional[Any] = None
    signal: Optional[bool] = None
    last_date: Optional[str] = None
    interval: Optional[str] = None
    error: Optional[str] = None

class FactorDef(BaseModel):
    id: str
    name: str
    formula: str
    description: str
    category: str
    is_system: bool = False
    # Scoring configuration
    weight: float = 1.0  # Factor weight for scoring (0.5-2.0)
    direction: str = "positive"  # "positive" (higher is better) or "negative" (lower is better)
    value_formula: Optional[str] = None  # Formula to extract raw value for percentile scoring

class FactorCreateRequest(BaseModel):
    name: str
    formula: str
    description: Optional[str] = ""
    category: Optional[str] = "Technical"

# Predefined Factors
SYSTEM_FACTORS = [
    # === 日线分析 (Daily Analysis) - 使用 CLOSE 收盘价 ===
    FactorDef(
        id="ma_bull",
        name="均线多头",
        formula="CLOSE > MA(CLOSE, 20)",
        description="收盘价站上20日均线",
        category="Daily",
        is_system=True
    ),
    FactorDef(
        id="rsi_oversold",
        name="RSI超卖",
        formula="RSI(CLOSE, 14) < 30",
        description="14日RSI低于30，处于超卖区间",
        category="Daily",
        is_system=True
    ),
    FactorDef(
        id="ma_golden_cross",
        name="均线金叉",
        formula="CROSS(MA(CLOSE, 5), MA(CLOSE, 10))",
        description="5日均线上穿10日均线",
        category="Daily",
        is_system=True
    ),
    FactorDef(
        id="vol_spike",
        name="放量突破",
        formula="VOLUME > MA(VOLUME, 20) * 2",
        description="成交量超过20日均量的2倍",
        category="Daily",
        is_system=True
    ),
    FactorDef(
        id="high_turnover",
        name="高换手率",
        formula="TURNOVER_RATE > 5",
        description="换手率超过5%",
        category="Daily",
        is_system=True
    ),
    FactorDef(
        id="high_amplitude",
        name="高振幅",
        formula="AMPLITUDE > 5",
        description="振幅超过5%",
        category="Daily",
        is_system=True
    ),
    FactorDef(
        id="turnover_surge",
        name="成交额放大",
        formula="TURNOVER > MA(TURNOVER, 20) * 2",
        description="成交额超过20日均额的2倍",
        category="Daily",
        is_system=True
    ),
    # === 日内交易 (Intraday Trading) - 使用 PRICE 当前价 ===
    FactorDef(
        id="intraday_ma_break",
        name="分钟级均线突破",
        formula="PRICE > MA(CLOSE_1D, 20)",
        description="当前价站上日线20日均线",
        category="Intraday",
        is_system=True
    ),
    FactorDef(
        id="intraday_vol_spike",
        name="分钟级放量",
        formula="VOLUME > MA(VOLUME, 20) * 2",
        description="成交量超过20周期均量的2倍",
        category="Intraday",
        is_system=True
    ),
    FactorDef(
        id="intraday_rsi_oversold",
        name="分钟级RSI超卖",
        formula="RSI(PRICE, 14) < 30",
        description="14周期RSI低于30",
        category="Intraday",
        is_system=True
    ),
    # === 价值因子 (Value) - 估值相关 ===
    FactorDef(
        id="low_pe",
        name="低市盈率",
        formula="PE < 15",
        description="动态市盈率低于15倍",
        category="Value",
        is_system=True,
        weight=1.5,
        direction="negative",
        value_formula="PE"
    ),
    FactorDef(
        id="low_pb",
        name="低市净率",
        formula="PB < 1",
        description="市净率低于1倍（破净）",
        category="Value",
        is_system=True,
        weight=1.2,
        direction="negative",
        value_formula="PB"
    ),
    FactorDef(
        id="value_stock",
        name="综合价值",
        formula="(PE < 20) & (PB < 2)",
        description="低估值：PE<20且PB<2",
        category="Value",
        is_system=True,
        weight=1.0,
        direction="positive"
    ),
    FactorDef(
        id="small_cap",
        name="小市值",
        formula="MARKET_CAP < 100",
        description="总市值低于100亿",
        category="Value",
        is_system=True,
        weight=0.8,
        direction="negative",
        value_formula="MARKET_CAP"
    ),
    # === 成长因子 (Growth) - 使用 ROE, REVENUE_GROWTH, PROFIT_GROWTH ===
    FactorDef(
        id="high_roe",
        name="高ROE",
        formula="ROE > 15",
        description="净资产收益率超过15%",
        category="Growth",
        is_system=True,
        weight=1.5,
        direction="positive",
        value_formula="ROE"
    ),
    FactorDef(
        id="revenue_growth",
        name="营收增长",
        formula="REVENUE_GROWTH > 20",
        description="主营业务收入增长率超过20%",
        category="Growth",
        is_system=True,
        weight=1.2,
        direction="positive",
        value_formula="REVENUE_GROWTH"
    ),
    FactorDef(
        id="profit_growth",
        name="利润增长",
        formula="PROFIT_GROWTH > 20",
        description="净利润增长率超过20%",
        category="Growth",
        is_system=True,
        weight=1.3,
        direction="positive",
        value_formula="PROFIT_GROWTH"
    ),
    FactorDef(
        id="high_growth",
        name="高成长",
        formula="(REVENUE_GROWTH > 15) & (PROFIT_GROWTH > 15)",
        description="营收和利润增速均超过15%",
        category="Growth",
        is_system=True,
        weight=1.0,
        direction="positive"
    ),
    # === 质量因子 (Quality) - 使用 DEBT_RATIO, CURRENT_RATIO, ROE ===
    FactorDef(
        id="low_debt",
        name="低负债",
        formula="DEBT_RATIO < 50",
        description="资产负债率低于50%",
        category="Quality",
        is_system=True,
        weight=1.2,
        direction="negative",
        value_formula="DEBT_RATIO"
    ),
    FactorDef(
        id="good_liquidity",
        name="良好流动性",
        formula="CURRENT_RATIO > 1.5",
        description="流动比率大于1.5",
        category="Quality",
        is_system=True,
        weight=1.0,
        direction="positive",
        value_formula="CURRENT_RATIO"
    ),
    FactorDef(
        id="quality_stock",
        name="优质股",
        formula="(ROE > 10) & (DEBT_RATIO < 60)",
        description="高ROE低负债：ROE>10%且负债率<60%",
        category="Quality",
        is_system=True,
        weight=1.0,
        direction="positive"
    ),
]



@factor_router.get("/list", response_model=List[FactorDef])
async def list_factors(db: Session = Depends(get_db)):
    # 1. Get system factors
    all_factors = list(SYSTEM_FACTORS)
    
    # 2. Get user factors from DB
    try:
        result = db.execute(text("SELECT id, name, formula, description, category FROM factors"))
        for row in result:
            all_factors.append(FactorDef(
                id=row[0],
                name=row[1],
                formula=row[2],
                description=row[3] or "",
                category=row[4] or "Custom",
                is_system=False
            ))
    except Exception as e:
        logger.error(f"Error fetching factors from DB: {e}")
        
    return all_factors

@factor_router.post("/create", response_model=FactorDef)
async def create_factor(request: FactorCreateRequest, db: Session = Depends(get_db)):
    # Simple validation: try to evaluate with MOCK string
    test_result = factor_service.evaluate_formula(request.formula, "MOCK", required_window=5)
    if not test_result["success"] and "Evaluation error" in test_result.get("error", ""):
        raise HTTPException(status_code=400, detail=f"Invalid formula: {test_result['error']}")
    
    factor_id = f"user_{uuid.uuid4().hex[:8]}"
    try:
        db.execute(
            text("INSERT INTO factors (id, name, formula, description, category, is_system) VALUES (:id, :name, :formula, :description, :category, 0)"),
            {"id": factor_id, "name": request.name, "formula": request.formula, "description": request.description, "category": "Custom"}
        )
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
        
    return FactorDef(
        id=factor_id,
        name=request.name,
        formula=request.formula,
        description=request.description or "",
        category="Custom",
        is_system=False
    )

@factor_router.post("/evaluate", response_model=FactorEvaluateResponse)
async def evaluate_factor(request: FactorEvaluateRequest):
    result = factor_service.evaluate_formula(
        formula=request.formula,
        symbol=request.symbol,
        interval=request.interval,
        required_window=request.required_window
    )
    return FactorEvaluateResponse(**result)


@factor_router.get("/variables")
async def list_variables():
    """List all available factor variables and their descriptions."""
    return factor_service.get_available_variables()


@factor_router.get("/intervals")
async def list_intervals():
    """List all available time intervals for factor calculation."""
    return factor_service.get_available_intervals()

@factor_router.delete("/{factor_id}")
async def delete_factor(factor_id: str, db: Session = Depends(get_db)):
    logger.info(f"Attempting to delete factor: {factor_id}")
    
    # Check if it's a system factor
    if any(f.id == factor_id for f in SYSTEM_FACTORS):
        logger.warning(f"Rejecting deletion of system factor: {factor_id}")
        raise HTTPException(status_code=403, detail="Cannot delete system factors")
        
    try:
        # Check if exists first for better feedback
        check_sql = text("SELECT id FROM factors WHERE id = :id")
        existing = db.execute(check_sql, {"id": factor_id}).fetchone()
        
        if not existing:
            logger.info(f"Factor {factor_id} not found in user database, but returning success for idempotency")
            return {"success": True}

        delete_sql = text("DELETE FROM factors WHERE id = :id")
        db.execute(delete_sql, {"id": factor_id})
        db.commit()
        logger.info(f"Successfully deleted factor: {factor_id}")
    except Exception as e:
        db.rollback()
        logger.error(f"Error during factor deletion: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
        
    return {"success": True}

def create_factor_router():
    return factor_router

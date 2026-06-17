"""API schemas for local market data operations."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class LocalMarketStatusData(BaseModel):
    db_path: str = Field(..., description="Local DuckDB market database path")
    latest_date: Optional[date] = Field(None, description="Latest imported trading date")
    symbols_count: int = Field(..., description="Number of symbols in the local database")


class ImportTdxDayDirRequest(BaseModel):
    day_file_dir: str = Field(..., description="Directory containing TDX .day files")


class LocalMarketSyncData(BaseModel):
    imported_rows: int = Field(..., description="Number of imported daily rows")
    db_path: str = Field(..., description="Local DuckDB market database path")
    latest_date: Optional[date] = Field(None, description="Latest imported trading date")


class BaoStockValidationRequest(BaseModel):
    symbols: Optional[List[str]] = Field(
        None,
        description="TDX symbols such as sh600000. If omitted, validate a local sample.",
    )
    start_date: Optional[date] = Field(None, description="Validation start date")
    end_date: Optional[date] = Field(None, description="Validation end date")
    sample_size: int = Field(
        default=100,
        ge=1,
        le=1000,
        description="Sample size used when symbols are omitted",
    )
    save_results: bool = Field(
        default=True,
        description="Persist validation checks into the local DuckDB database",
    )


class BaoStockValidationData(BaseModel):
    run_id: str
    checked_symbols: int
    checked_rows: int
    failed_checks: int
    warning_checks: int
    saved_checks: int
    started_at: datetime
    completed_at: datetime
    messages: List[str] = Field(default_factory=list)

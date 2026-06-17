"""Local market data API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool

from histock.market.service import get_local_market_data_service
from histock.market.validation import BaoStockQualityValidator

from ..schemas import SuccessResponse
from ..schemas.local_market import (
    BaoStockValidationData,
    BaoStockValidationRequest,
    ImportTdxDayDirRequest,
    LocalMarketStatusData,
    LocalMarketSyncData,
)


def create_local_market_router() -> APIRouter:
    router = APIRouter(prefix="/local-market", tags=["Local Market"])

    @router.get(
        "/status",
        response_model=SuccessResponse[LocalMarketStatusData],
        summary="Get local market database status",
    )
    async def get_local_market_status():
        service = get_local_market_data_service()
        latest_date = await run_in_threadpool(service.repository.get_latest_date)
        symbols = await run_in_threadpool(service.repository.get_symbols)
        return SuccessResponse.create(
            data=LocalMarketStatusData(
                db_path=str(service.db_path),
                latest_date=latest_date,
                symbols_count=len(symbols),
            ),
            msg="Local market status retrieved successfully",
        )

    @router.post(
        "/import-tdx-day-dir",
        response_model=SuccessResponse[LocalMarketSyncData],
        summary="Import local TDX .day files",
    )
    async def import_tdx_day_dir(request: ImportTdxDayDirRequest):
        service = get_local_market_data_service()
        try:
            result = await run_in_threadpool(
                service.import_tdx_day_dir,
                request.day_file_dir,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to import TDX day files: {exc}",
            ) from exc

        return SuccessResponse.create(
            data=LocalMarketSyncData(
                imported_rows=result.imported_rows,
                db_path=str(result.db_path),
                latest_date=result.latest_date,
            ),
            msg="TDX day files imported successfully",
        )

    @router.post(
        "/download-full-daily",
        response_model=SuccessResponse[LocalMarketSyncData],
        summary="Download and import the full TDX daily package",
    )
    async def download_full_daily_package():
        service = get_local_market_data_service()
        try:
            result = await run_in_threadpool(
                service.download_and_import_full_daily_package
            )
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to download and import TDX daily package: {exc}",
            ) from exc

        return SuccessResponse.create(
            data=LocalMarketSyncData(
                imported_rows=result.imported_rows,
                db_path=str(result.db_path),
                latest_date=result.latest_date,
            ),
            msg="TDX daily package imported successfully",
        )

    @router.post(
        "/validate/baostock",
        response_model=SuccessResponse[BaoStockValidationData],
        summary="Validate local daily bars with BaoStock",
    )
    async def validate_with_baostock(request: BaoStockValidationRequest):
        validator = BaoStockQualityValidator()
        try:
            if request.symbols:
                if not request.start_date or not request.end_date:
                    raise HTTPException(
                        status_code=400,
                        detail="start_date and end_date are required when symbols are provided",
                    )
                summary = await run_in_threadpool(
                    validator.validate_symbols,
                    request.symbols,
                    request.start_date,
                    request.end_date,
                    request.save_results,
                )
            else:
                summary = await run_in_threadpool(
                    validator.validate_latest_sample,
                    request.sample_size,
                    3,
                    request.save_results,
                )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"BaoStock validation failed: {exc}",
            ) from exc

        return SuccessResponse.create(
            data=BaoStockValidationData(**summary.__dict__),
            msg="BaoStock validation completed",
        )

    return router

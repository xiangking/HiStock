"""Data source management API routes."""

from fastapi import APIRouter, HTTPException

from ...services.data_source_service import get_data_source_settings_service
from ..schemas import SuccessResponse
from ..schemas.data_source import (
    DataSourceInfo,
    DataSourceListData,
    UpdateDataSourceRequest,
)


def create_data_sources_router() -> APIRouter:
    router = APIRouter(prefix="/data-sources", tags=["Data Sources"])
    service = get_data_source_settings_service()

    @router.get(
        "",
        response_model=SuccessResponse[DataSourceListData],
        summary="List data sources",
        description="List local market data sources and their startup settings.",
    )
    async def list_data_sources():
        sources = [DataSourceInfo(**source) for source in service.list_sources()]
        return SuccessResponse.create(
            data=DataSourceListData(sources=sources),
            msg="Data sources retrieved successfully",
        )

    @router.put(
        "/{source_id}",
        response_model=SuccessResponse[DataSourceInfo],
        summary="Update data source startup setting",
        description="Enable or disable a local data source on the next backend startup.",
    )
    async def update_data_source(
        source_id: str,
        request: UpdateDataSourceRequest,
    ):
        try:
            source = service.update_startup_enabled(
                source_id=source_id,
                enabled=request.startup_enabled,
            )
        except KeyError as exc:
            raise HTTPException(
                status_code=404,
                detail=f"Unknown data source: {source_id}",
            ) from exc

        return SuccessResponse.create(
            data=DataSourceInfo(**source),
            msg="Data source updated successfully",
        )

    return router


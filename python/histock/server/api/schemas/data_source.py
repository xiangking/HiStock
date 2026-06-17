"""Data source management API schemas."""

from typing import List

from pydantic import BaseModel, Field


class DataSourceInfo(BaseModel):
    id: str = Field(..., description="Stable data source identifier")
    name: str = Field(..., description="Display name")
    description: str = Field(..., description="Human-readable description")
    free_tier: str = Field(..., description="Free tier summary")
    markets: List[str] = Field(default_factory=list, description="Covered markets")
    data_types: List[str] = Field(
        default_factory=list,
        description="Supported data categories",
    )
    limitations: List[str] = Field(
        default_factory=list,
        description="Known free-tier or upstream limitations",
    )
    docs_url: str = Field(..., description="Documentation URL")
    implemented: bool = Field(
        ...,
        description="Whether this source currently has a backend adapter",
    )
    requires_api_key: bool = Field(
        ...,
        description="Whether the source requires a user-provided API key",
    )
    default_startup_enabled: bool = Field(
        ...,
        description="Default startup state when no user setting exists",
    )
    startup_enabled: bool = Field(
        ...,
        description="Whether the adapter should be enabled on next backend startup",
    )


class DataSourceListData(BaseModel):
    sources: List[DataSourceInfo] = Field(..., description="Configured data sources")


class UpdateDataSourceRequest(BaseModel):
    startup_enabled: bool = Field(
        ...,
        description="Whether to enable this data source on backend startup",
    )


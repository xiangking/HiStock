"""Local data source settings service."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List

from loguru import logger

from histock.utils.env import ensure_system_env_dir


@dataclass(frozen=True)
class DataSourceDefinition:
    id: str
    name: str
    description: str
    free_tier: str
    markets: List[str]
    data_types: List[str]
    limitations: List[str]
    docs_url: str
    implemented: bool
    requires_api_key: bool
    default_startup_enabled: bool


DATA_SOURCE_DEFINITIONS: tuple[DataSourceDefinition, ...] = (
    DataSourceDefinition(
        id="tdx_local",
        name="Local TDX",
        description="Local DuckDB A-share daily market database built from TongDaXin .day files.",
        free_tier="Free and keyless",
        markets=["CN"],
        data_types=["Daily prices", "Historical prices", "Local validation"],
        limitations=[
            "Uses end-of-day data; not a true real-time quote source.",
            "Requires an initial TDX daily package import before it has data.",
        ],
        docs_url="https://www.tdx.com.cn/article/vipdata.html",
        implemented=True,
        requires_api_key=False,
        default_startup_enabled=True,
    ),
    DataSourceDefinition(
        id="akshare",
        name="AKShare",
        description="Free Chinese market data adapter for A-share search, quotes, indices, and common financial datasets.",
        free_tier="Free and keyless",
        markets=["CN", "HK"],
        data_types=["Search", "Quotes", "Historical prices", "Indices"],
        limitations=[
            "Uses public web data endpoints, so availability can vary.",
            "Some calls may be slow or rate-limited by upstream sites.",
        ],
        docs_url="https://akshare.akfamily.xyz/",
        implemented=True,
        requires_api_key=False,
        default_startup_enabled=False,
    ),
    DataSourceDefinition(
        id="baostock",
        name="BaoStock",
        description="Free A-share historical market data source with a lightweight Python SDK.",
        free_tier="Free and keyless",
        markets=["CN"],
        data_types=["Historical prices", "Basic stock data"],
        limitations=[
            "Mainly covers mainland China securities.",
            "Login happens lazily unless explicit pre-login is enabled.",
        ],
        docs_url="http://baostock.com/",
        implemented=True,
        requires_api_key=False,
        default_startup_enabled=False,
    ),
    DataSourceDefinition(
        id="yfinance",
        name="Yahoo Finance",
        description="Free global market data source used through yfinance for stocks, ETFs, indices, and basic fundamentals.",
        free_tier="Free and keyless",
        markets=["US", "HK", "Global"],
        data_types=["Search", "Quotes", "Historical prices", "Basic fundamentals"],
        limitations=[
            "Unofficial Yahoo Finance access; best suited for personal research.",
            "Not appropriate as the only source for production-grade data.",
        ],
        docs_url="https://github.com/ranaroussi/yfinance",
        implemented=True,
        requires_api_key=False,
        default_startup_enabled=True,
    ),
)


class DataSourceSettingsService:
    """Persist and expose local data source startup settings."""

    def __init__(self, config_path: Path | None = None):
        self.config_path = config_path or ensure_system_env_dir() / "data_sources.json"

    def _load_startup_overrides(self) -> Dict[str, bool]:
        if not self.config_path.exists():
            return {}

        try:
            payload = json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Failed to read data source settings: {}", exc)
            return {}

        raw_sources = payload.get("sources", {})
        if not isinstance(raw_sources, dict):
            return {}

        overrides: Dict[str, bool] = {}
        for source_id, source_config in raw_sources.items():
            if isinstance(source_config, dict) and isinstance(
                source_config.get("startup_enabled"), bool
            ):
                overrides[str(source_id)] = source_config["startup_enabled"]
        return overrides

    def _save_startup_overrides(self, overrides: Dict[str, bool]) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "sources": {
                source_id: {"startup_enabled": enabled}
                for source_id, enabled in sorted(overrides.items())
            },
        }
        tmp_path = self.config_path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(self.config_path)

    def list_sources(self) -> List[dict]:
        overrides = self._load_startup_overrides()
        return [
            {
                **asdict(source),
                "startup_enabled": overrides.get(
                    source.id,
                    source.default_startup_enabled,
                ),
            }
            for source in DATA_SOURCE_DEFINITIONS
        ]

    def get_startup_enabled_source_ids(self) -> List[str]:
        return [
            source["id"]
            for source in self.list_sources()
            if source["implemented"] and source["startup_enabled"]
        ]

    def update_startup_enabled(self, source_id: str, enabled: bool) -> dict:
        known_sources = {source.id: source for source in DATA_SOURCE_DEFINITIONS}
        if source_id not in known_sources:
            raise KeyError(source_id)

        overrides = self._load_startup_overrides()
        overrides[source_id] = enabled
        self._save_startup_overrides(overrides)

        return next(source for source in self.list_sources() if source["id"] == source_id)


_data_source_settings_service: DataSourceSettingsService | None = None


def get_data_source_settings_service() -> DataSourceSettingsService:
    global _data_source_settings_service
    if _data_source_settings_service is None:
        _data_source_settings_service = DataSourceSettingsService()
    return _data_source_settings_service

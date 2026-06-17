"""System related API routes."""

import os
from ipaddress import ip_address
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Request, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ....config.constants import REGION_DEFAULT_TICKERS
from ....utils.i18n_utils import detect_user_region_async
from ...config.settings import get_settings
from ...db import get_db
from ...db.init_db import DatabaseInitializer
from ....utils.env import (
    get_data_dir,
    get_default_data_dir,
    get_storage_config_path,
    get_system_env_path,
    save_data_dir,
)
from ..schemas import AppInfoData, HealthCheckData, SuccessResponse


class StorageSettingsRequest(BaseModel):
    data_dir: str = Field(..., min_length=1)


def _get_client_ip(request: Request) -> Optional[str]:
    """Extract client IP from request, considering reverse proxy headers."""
    # Check X-Forwarded-For header (common for reverse proxies)
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        # Take the first IP in the chain (original client)
        return forwarded_for.split(",")[0].strip()

    # Check X-Real-IP header (nginx)
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip

    # Fallback to direct client
    if request.client:
        return request.client.host

    return None


def _ensure_local_request(request: Request) -> None:
    """Allow destructive local maintenance actions only from loopback clients."""
    if not request.client:
        raise HTTPException(status_code=403, detail="Local access required")

    try:
        client_ip = ip_address(request.client.host)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Local access required") from exc

    if not client_ip.is_loopback:
        raise HTTPException(status_code=403, detail="Local access required")


def create_system_router() -> APIRouter:
    """Create system related routes."""
    router = APIRouter(prefix="/system", tags=["System"])
    settings = get_settings()

    @router.get(
        "/info",
        response_model=SuccessResponse[AppInfoData],
        summary="Get application info",
        description="Get HiStock application basic information including name, version and environment",
    )
    async def get_app_info():
        """Get application basic information."""
        app_info = AppInfoData(
            name=settings.APP_NAME,
            version=settings.APP_VERSION,
            environment=settings.APP_ENVIRONMENT,
        )
        return SuccessResponse.create(
            data=app_info, msg="Application info retrieved successfully"
        )

    @router.get(
        "/health",
        response_model=SuccessResponse[HealthCheckData],
        summary="Health check",
        description="Check service running status and version information",
    )
    async def health_check():
        """Service health status check."""
        health_data = HealthCheckData(
            status="healthy", version=settings.APP_VERSION, timestamp=datetime.now()
        )
        return SuccessResponse.create(
            data=health_data, msg="Service is running normally"
        )

    @router.get(
        "/storage",
        response_model=SuccessResponse[dict],
        summary="Get local storage settings",
        description="Get the configured local data directory.",
    )
    async def get_storage_settings():
        data_dir = get_data_dir()
        return SuccessResponse.create(
            data={
                "data_dir": str(data_dir),
                "default_data_dir": str(get_default_data_dir()),
                "config_path": str(get_storage_config_path()),
                "exists": data_dir.exists(),
            },
            msg="Storage settings retrieved successfully",
        )

    @router.put(
        "/storage",
        response_model=SuccessResponse[dict],
        summary="Update local storage settings",
        description="Set the local data directory used for databases and market data after restart.",
    )
    async def update_storage_settings(
        request: Request,
        payload: StorageSettingsRequest,
    ):
        if request.client:
            try:
                client_ip = ip_address(request.client.host)
            except ValueError:
                client_ip = None
            if client_ip is not None and not client_ip.is_loopback:
                raise HTTPException(status_code=403, detail="Local access required")
        try:
            data_dir = save_data_dir(payload.data_dir)
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to set data directory: {exc}",
            ) from exc

        return SuccessResponse.create(
            data={
                "data_dir": str(data_dir),
                "default_data_dir": str(get_default_data_dir()),
                "config_path": str(get_storage_config_path()),
                "restart_required": True,
            },
            msg="Storage settings updated. Restart HiStock to apply it fully.",
        )

    @router.get(
        "/default-tickers",
        response_model=SuccessResponse[dict],
        summary="Get default tickers for homepage",
        description="Get region-aware default tickers based on user's IP location",
    )
    async def get_default_tickers(
        request: Request,
        region: Optional[str] = None,
    ):
        """Get default tickers for homepage based on user region.

        Returns region-appropriate stock tickers that the user can access.
        For China mainland users, returns A-share indices (accessible via akshare/baostock).
        For other regions, returns globally accessible indices.

        Args:
            request: FastAPI request object for extracting client IP.
            region: Optional region override for testing (cn or default).
        """
        # If region is manually specified and valid, use it directly
        if region and region in REGION_DEFAULT_TICKERS:
            detected_region = region
        else:
            # Get client IP and detect region
            client_ip = _get_client_ip(request)
            detected_region = await detect_user_region_async(client_ip)

        # Get default tickers for the detected region
        tickers = REGION_DEFAULT_TICKERS.get(
            detected_region, REGION_DEFAULT_TICKERS["default"]
        )

        return SuccessResponse.create(
            data={
                "region": detected_region,
                "tickers": tickers,
            },
            msg="Default tickers retrieved successfully",
        )

    @router.post(
        "/factory-reset",
        response_model=SuccessResponse[dict],
        summary="Factory reset system",
        description="Clear all data and reset system to initial state. WARNING: This action is irreversible.",
    )
    async def factory_reset(request: Request, db: Session = Depends(get_db)):
        """Execute factory reset."""
        _ensure_local_request(request)

        try:
            # 1. Clear Database Tables
            # We use raw SQL to ensure everything is wiped cleanly
            tables_to_clear = [
                "conversation_items",
                "conversations",
                "tasks",
                "watchlist_items",
                "watchlists",
                "factors",
            ]
            
            for table in tables_to_clear:
                db.execute(text(f"DELETE FROM {table}"))
            
            # Delete agents (will be re-initialized)
            db.execute(text("DELETE FROM agents"))
            
            db.commit()

            # 2. Re-initialize Default Data
            initializer = DatabaseInitializer(db_manager=None)
            initializer.initialize_basic_data()
            
            # 3. Reset API Keys in .env
            try:
                from histock.config.loader import get_config_loader
                
                loader = get_config_loader()
                providers = loader.list_providers()
                
                env_vars_to_clear = set()
                for p in providers:
                    p_cfg = loader.load_provider_config(p)
                    if p_cfg and "connection" in p_cfg:
                        if "api_key_env" in p_cfg["connection"]:
                            env_vars_to_clear.add(p_cfg["connection"]["api_key_env"])
                        if "endpoint_env" in p_cfg["connection"]:
                            env_vars_to_clear.add(p_cfg["connection"]["endpoint_env"])

                env_path = get_system_env_path()
                if env_path.exists():
                    with open(env_path, "r", encoding="utf-8") as f:
                        lines = f.readlines()
                    
                    new_lines = []
                    for line in lines:
                        # clear matching env vars
                        key_part = line.split("=")[0].strip()
                        if key_part in env_vars_to_clear:
                            new_lines.append(f"{key_part}=\n")
                            # Also clear from runtime environment
                            if key_part in os.environ:
                                del os.environ[key_part]
                        else:
                            new_lines.append(line)
                    
                    with open(env_path, "w", encoding="utf-8") as f:
                        f.writelines(new_lines)
                        
                # 4. Refresh internal config state
                loader.clear_cache()  # Clear provider/agent caches
                from histock.config.manager import get_config_manager
                get_config_manager()._config = loader.load_config()
                
            except Exception:
                # Log but don't fail the whole reset if env part fails (e.g. permission)
                pass

            return SuccessResponse.create(msg="System factory reset completed")

        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail=f"Factory reset failed: {str(e)}")

    return router

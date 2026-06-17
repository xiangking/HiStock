"""FastAPI application factory for HiStock Server."""

import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from ...adapters.assets import get_adapter_manager
from ...market.service import get_local_market_data_service
from ...utils.env import ensure_system_env_dir, get_system_env_path
from ..config.settings import get_settings
from ..db import init_database
from ..services.data_source_service import get_data_source_settings_service
from .exceptions import (
    APIException,
    api_exception_handler,
    general_exception_handler,
    validation_exception_handler,
)
from .routers.agent import create_agent_router
from .routers.agent_stream import create_agent_stream_router
from .routers.boardroom import create_boardroom_router
from .routers.conversation import create_conversation_router
from .routers.data_sources import create_data_sources_router
from .routers.factor import create_factor_router
from .routers.i18n import create_i18n_router
from .routers.local_market import create_local_market_router
from .routers.models import create_models_router
from .routers.news import create_news_router
from .routers.system import create_system_router
from .routers.task import create_task_router
from .routers.user_profile import create_user_profile_router
from .routers.watchlist import create_watchlist_router
from .schemas import AppInfoData, SuccessResponse


def _ensure_system_env_and_load() -> None:
    """Ensure the system `.env` exists and is loaded; use only the system path.

    Behavior:
    - If the system `.env` exists, load it with `override=True`.
    - If not, and the repository has `.env.example`, copy it to the system path and then load.
    - Do not create or load the repository root `.env`.
    """
    try:
        repo_root = Path(__file__).resolve().parents[4]
        sys_env = get_system_env_path()
        example_file = repo_root / ".env.example"

        try:
            import shutil

            if not sys_env.exists() and example_file.exists():
                ensure_system_env_dir()
                shutil.copy(example_file, sys_env)
        except Exception:
            pass

        # Load system .env into process environment
        if sys_env.exists():
            try:
                from dotenv import load_dotenv

                load_dotenv(sys_env, override=True)
            except Exception:
                # Fallback manual parsing
                try:
                    with open(sys_env, "r", encoding="utf-8") as f:
                        for line in f:
                            line = line.strip()
                            if line and not line.startswith("#") and "=" in line:
                                key, value = line.split("=", 1)
                                key = key.strip()
                                value = value.strip()
                                if (value.startswith('"') and value.endswith('"')) or (
                                    value.startswith("'") and value.endswith("'")
                                ):
                                    value = value[1:-1]
                                os.environ[key] = value
                except Exception:
                    pass
    except Exception:
        # Do not block app creation if any step fails
        pass


def _run_local_tdx_first_start_sync_in_background() -> None:
    """Run first-start local market sync without blocking the desktop backend."""
    try:
        sync_result = get_local_market_data_service().ensure_full_daily_package_imported()
        if sync_result is not None:
            logger.info(
                "✓ Local TDX first-start sync completed: rows={}, latest_date={}",
                sync_result.imported_rows,
                sync_result.latest_date,
            )
    except Exception as e:
        logger.warning(f"✗ Local TDX first-start sync failed: {e}")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    # Ensure .env exists and is loaded before reading settings
    _ensure_system_env_and_load()
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Startup
        logger.info(
            f"HiStock Server starting up on {settings.API_HOST}:{settings.API_PORT}..."
        )

        # Initialize database tables
        try:
            logger.info("Initializing database tables...")
            success = init_database(force=False)
            if success:
                logger.info("✓ Database initialized")
            else:
                logger.info("✗ Database initialization reported failure")
        except Exception as e:
            logger.info(f"✗ Database initialization error: {e}")

        # Initialize and configure adapters
        try:
            logger.info("Configuring data adapters...")
            manager = get_adapter_manager()
            data_source_settings = get_data_source_settings_service()
            enabled_sources = set(data_source_settings.get_startup_enabled_source_ids())

            # Configure local TDX daily database first so A-share historical data
            # uses the local DuckDB cache before remote fallbacks.
            if "tdx_local" in enabled_sources:
                try:
                    manager.configure_local_tdx()
                    logger.info("✓ Local TDX adapter configured")
                    threading.Thread(
                        target=_run_local_tdx_first_start_sync_in_background,
                        name="histock-tdx-first-start-sync",
                        daemon=True,
                    ).start()
                except Exception as e:
                    logger.info(f"✗ Local TDX first-start setup failed: {e}")
            else:
                logger.info("Local TDX adapter disabled by local data source settings")

            # Configure AKShare (free, no API key required, optimized)
            if "akshare" in enabled_sources:
                try:
                    manager.configure_akshare()
                    logger.info("✓ AKShare adapter configured (optimized)")
                except Exception as e:
                    logger.info(f"✗ AKShare adapter failed: {e}")
            else:
                logger.info("AKShare adapter disabled by local data source settings")

            # Configure Yahoo Finance (free, no API key required)
            if "yfinance" in enabled_sources:
                try:
                    manager.configure_yfinance()
                    logger.info("✓ Yahoo Finance adapter configured")
                except Exception as e:
                    logger.info(f"✗ Yahoo Finance adapter failed: {e}")
            else:
                logger.info("Yahoo Finance adapter disabled by local data source settings")

            # Configure BaoStock (free, no API key required)
            if "baostock" in enabled_sources:
                try:
                    manager.configure_baostock()
                    logger.info("✓ BaoStock adapter configured")
                except Exception as e:
                    logger.error(f"✗ BaoStock adapter failed: {e}")
            else:
                logger.info("BaoStock adapter disabled by local data source settings")

            logger.info("Data adapters configuration completed")

        except Exception as e:
            logger.info(f"Error configuring adapters: {e}")

        yield
        # Shutdown
        logger.info("HiStock Server shutting down...")

    app = FastAPI(
        title="HiStock Server API",
        description="A community-driven, multi-agent platform for financial applications",
        version=settings.APP_VERSION,
        lifespan=lifespan,
        docs_url="/docs" if settings.API_DEBUG else None,
        redoc_url="/redoc" if settings.API_DEBUG else None,
    )

    # Add exception handlers
    _add_exception_handlers(app)

    # Add middleware
    _add_middleware(app, settings)

    # Add routes
    _add_routes(app, settings)

    return app


def _add_middleware(app: FastAPI, settings) -> None:
    """Add middleware to the application."""
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Custom logging middleware removed


def _add_exception_handlers(app: FastAPI) -> None:
    """Add exception handlers to the application."""
    app.add_exception_handler(APIException, api_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)


API_PREFIX = "/api/v1"


def _add_routes(app: FastAPI, settings) -> None:
    """Add routes to the application."""

    # Root endpoint
    @app.get("/", response_model=SuccessResponse[AppInfoData])
    async def home_page():
        return SuccessResponse.create(
            data=AppInfoData(
                name=settings.APP_NAME,
                version=settings.APP_VERSION,
                environment=settings.APP_ENVIRONMENT,
            ),
            msg="Welcome to HiStock Server API",
        )

    @app.get(f"{API_PREFIX}/healthz", response_model=SuccessResponse)
    async def health_check():
        return SuccessResponse.create(msg="Welcome to HiStock!")

    # Include i18n router
    app.include_router(create_i18n_router(), prefix=API_PREFIX)

    # Include system router
    app.include_router(create_system_router(), prefix=API_PREFIX)

    # Include models router
    app.include_router(create_models_router(), prefix=API_PREFIX)

    # Include data source router
    app.include_router(create_data_sources_router(), prefix=API_PREFIX)

    # Include local market router
    app.include_router(create_local_market_router(), prefix=API_PREFIX)

    # Include watchlist router
    app.include_router(create_watchlist_router(), prefix=API_PREFIX)

    # Include conversation router
    app.include_router(create_conversation_router(), prefix=API_PREFIX)

    # Include boardroom router
    app.include_router(create_boardroom_router(), prefix=API_PREFIX)

    app.include_router(create_news_router(), prefix=API_PREFIX)

    # Include user profile router
    app.include_router(create_user_profile_router(), prefix=API_PREFIX)

    # Include agent stream router
    app.include_router(create_agent_stream_router(), prefix=API_PREFIX)

    # Include agent router
    app.include_router(create_agent_router(), prefix=API_PREFIX)

    # Include task router
    app.include_router(create_task_router(), prefix=API_PREFIX)

    app.include_router(create_factor_router(), prefix=API_PREFIX)


# For uvicorn
app = create_app()

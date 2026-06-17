"""Utilities for resolving system-level .env paths consistently across OSes.

Provides helpers to locate the OS user configuration directory for HiStock
and to construct the system `.env` file path. This centralizes path logic so
other modules can mirror or write environment variables consistently.
"""

import os
import json
from pathlib import Path


STORAGE_CONFIG_FILENAME = "storage.json"


def get_system_env_dir() -> Path:
    """Return the OS user configuration directory for HiStock.

    - macOS: ~/Library/Application Support/HiStock
    - Linux: ~/.config/histock
    - Windows: %APPDATA%\\HiStock
    """
    home = Path.home()
    # Windows
    if os.name == "nt":
        appdata = os.getenv("APPDATA")
        base = Path(appdata) if appdata else (home / "AppData" / "Roaming")
        return base / "HiStock"
    # macOS (posix with darwin kernel)
    if sys_platform_is_darwin():
        # Correct macOS Application Support directory path
        return home / "Library" / "Application Support" / "HiStock"
    # Linux and other Unix-like
    return home / ".config" / "histock"


def get_system_env_path() -> Path:
    """Return the full path to the system `.env` file."""
    return get_system_env_dir() / ".env"


def ensure_system_env_dir() -> Path:
    """Ensure the system config directory exists and return it."""
    d = get_system_env_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_default_data_dir() -> Path:
    """Return the default directory for large HiStock runtime data."""
    return get_system_env_dir()


def get_storage_config_path() -> Path:
    """Return the path to the local storage configuration file."""
    return get_system_env_dir() / STORAGE_CONFIG_FILENAME


def get_data_dir() -> Path:
    """Return the user-configured data directory, falling back to the default."""
    env_dir = os.getenv("HISTOCK_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser()

    config_path = get_storage_config_path()
    if config_path.exists():
        try:
            payload = json.loads(config_path.read_text(encoding="utf-8"))
            data_dir = payload.get("data_dir")
            if isinstance(data_dir, str) and data_dir.strip():
                return Path(data_dir).expanduser()
        except Exception:
            pass

    return get_default_data_dir()


def ensure_data_dir() -> Path:
    """Ensure the configured data directory exists and return it."""
    d = get_data_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_data_dir(data_dir: str | Path) -> Path:
    """Persist the user-selected data directory."""
    resolved = Path(data_dir).expanduser().resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    ensure_system_env_dir()
    payload = {"version": 1, "data_dir": str(resolved)}
    config_path = get_storage_config_path()
    tmp_path = config_path.with_suffix(".tmp")
    tmp_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp_path.replace(config_path)
    return resolved


def sys_platform_is_darwin() -> bool:
    """Detect macOS platform without importing `platform` globally."""
    try:
        import sys

        return sys.platform == "darwin"
    except Exception:
        return False


def agent_debug_mode_enabled() -> bool:
    """Return whether agent debug mode is enabled via environment.

    Checks `AGENT_DEBUG_MODE`.
    """
    flag = os.getenv("AGENT_DEBUG_MODE", "false")
    return str(flag).lower() == "true"

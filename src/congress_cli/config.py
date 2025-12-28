"""Configuration management for congress-cli.

Handles API keys and settings storage in ~/.congress-cli/.env
"""

import os
from pathlib import Path
from typing import Optional

# Configuration paths
CONFIG_DIR = Path.home() / ".congress-cli"
ENV_FILE = CONFIG_DIR / ".env"


def _load_env_file() -> dict[str, str]:
    """Load environment variables from config file.

    Returns:
        Dictionary of key-value pairs from .env file
    """
    if not ENV_FILE.exists():
        return {}

    config = {}
    with open(ENV_FILE, "r") as f:
        for line in f:
            line = line.strip()
            # Skip comments and empty lines
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                key = key.strip()
                # Remove quotes from value
                value = value.strip().strip('"').strip("'")
                config[key] = value
    return config


def get_fmp_api_key() -> Optional[str]:
    """Get FMP API key from environment or config file.

    Environment variable CONGRESS_CLI_FMP_API_KEY takes precedence.

    Returns:
        API key if found, None otherwise
    """
    # Check environment first
    env_key = os.environ.get("CONGRESS_CLI_FMP_API_KEY")
    if env_key:
        return env_key

    # Fall back to config file
    config = _load_env_file()
    return config.get("FMP_API_KEY")


def set_fmp_api_key(api_key: str) -> None:
    """Save FMP API key to config file.

    Creates config directory if needed. Sets secure file permissions.

    Args:
        api_key: The API key to save
    """
    # Create config directory
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    # Load existing config to preserve other settings
    config = _load_env_file()
    config["FMP_API_KEY"] = api_key

    # Write config file
    with open(ENV_FILE, "w") as f:
        for key, value in config.items():
            f.write(f'{key}="{value}"\n')

    # Set secure permissions (owner read/write only)
    ENV_FILE.chmod(0o600)


def config_exists() -> bool:
    """Check if configuration file exists.

    Returns:
        True if config file exists
    """
    return ENV_FILE.exists()


def get_config_path() -> Path:
    """Get path to configuration file.

    Returns:
        Path to .env config file
    """
    return ENV_FILE

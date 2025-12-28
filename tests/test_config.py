"""Tests for config module."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest


class TestConfigModule:
    """Tests for config management."""

    def test_load_env_file_empty(self):
        """Test loading non-existent env file."""
        from congress_cli.config import _load_env_file

        with patch("congress_cli.config.ENV_FILE") as mock_file:
            mock_file.exists.return_value = False
            result = _load_env_file()
            assert result == {}

    def test_load_env_file_with_content(self):
        """Test loading env file with content."""
        from congress_cli.config import _load_env_file

        with tempfile.NamedTemporaryFile(mode='w', suffix='.env', delete=False) as f:
            f.write('FMP_API_KEY="testkey123"\n')
            f.write('OTHER_KEY=othervalue\n')
            f.write('# Comment line\n')
            f.write('\n')  # Empty line
            temp_path = f.name

        try:
            with patch("congress_cli.config.ENV_FILE", Path(temp_path)):
                result = _load_env_file()
                assert result.get("FMP_API_KEY") == "testkey123"
                assert result.get("OTHER_KEY") == "othervalue"
        finally:
            os.unlink(temp_path)

    def test_get_fmp_api_key_from_env(self):
        """Test getting API key from environment variable."""
        from congress_cli.config import get_fmp_api_key

        with patch.dict(os.environ, {"CONGRESS_CLI_FMP_API_KEY": "envkey123"}):
            assert get_fmp_api_key() == "envkey123"

    def test_get_fmp_api_key_env_overrides_file(self):
        """Test environment variable overrides config file."""
        from congress_cli.config import get_fmp_api_key

        with tempfile.NamedTemporaryFile(mode='w', suffix='.env', delete=False) as f:
            f.write('FMP_API_KEY="filekey123"\n')
            temp_path = f.name

        try:
            with patch("congress_cli.config.ENV_FILE", Path(temp_path)):
                with patch.dict(os.environ, {"CONGRESS_CLI_FMP_API_KEY": "envkey123"}):
                    # Env should override file
                    assert get_fmp_api_key() == "envkey123"
        finally:
            os.unlink(temp_path)

    def test_get_fmp_api_key_from_file(self):
        """Test getting API key from config file when env not set."""
        from congress_cli.config import get_fmp_api_key

        with tempfile.NamedTemporaryFile(mode='w', suffix='.env', delete=False) as f:
            f.write('FMP_API_KEY="filekey456"\n')
            temp_path = f.name

        try:
            with patch("congress_cli.config.ENV_FILE", Path(temp_path)):
                # Clear env var if set
                with patch.dict(os.environ, {}, clear=True):
                    # Remove CONGRESS_CLI_FMP_API_KEY if exists
                    os.environ.pop("CONGRESS_CLI_FMP_API_KEY", None)
                    assert get_fmp_api_key() == "filekey456"
        finally:
            os.unlink(temp_path)

    def test_set_fmp_api_key(self):
        """Test saving API key to config file."""
        from congress_cli.config import set_fmp_api_key, get_fmp_api_key, _load_env_file

        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / ".congress-cli"
            env_file = config_dir / ".env"

            with patch("congress_cli.config.CONFIG_DIR", config_dir):
                with patch("congress_cli.config.ENV_FILE", env_file):
                    # Clear env var
                    with patch.dict(os.environ, {}, clear=True):
                        os.environ.pop("CONGRESS_CLI_FMP_API_KEY", None)

                        # Set key
                        set_fmp_api_key("newkey789")

                        # Verify file was created
                        assert env_file.exists()

                        # Verify content
                        config = _load_env_file()
                        assert config.get("FMP_API_KEY") == "newkey789"

                        # Verify permissions (600 = owner read/write only)
                        import stat
                        mode = env_file.stat().st_mode
                        assert mode & 0o777 == 0o600

    def test_set_fmp_api_key_preserves_existing(self):
        """Test that setting API key preserves other config values."""
        from congress_cli.config import set_fmp_api_key, _load_env_file

        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / ".congress-cli"
            config_dir.mkdir(parents=True)
            env_file = config_dir / ".env"

            # Pre-populate with other config
            with open(env_file, 'w') as f:
                f.write('OTHER_SETTING="keep_this"\n')

            with patch("congress_cli.config.CONFIG_DIR", config_dir):
                with patch("congress_cli.config.ENV_FILE", env_file):
                    set_fmp_api_key("newkey")

                    config = _load_env_file()
                    assert config.get("FMP_API_KEY") == "newkey"
                    assert config.get("OTHER_SETTING") == "keep_this"

    def test_config_exists(self):
        """Test config_exists function."""
        from congress_cli.config import config_exists

        with tempfile.TemporaryDirectory() as temp_dir:
            env_file = Path(temp_dir) / ".env"

            with patch("congress_cli.config.ENV_FILE", env_file):
                assert config_exists() is False

                env_file.touch()
                assert config_exists() is True

    def test_get_config_path(self):
        """Test get_config_path returns correct path."""
        from congress_cli.config import get_config_path, ENV_FILE

        assert get_config_path() == ENV_FILE

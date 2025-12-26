"""Tests for configuration source priority.

These tests verify that the priority order is:
1. CLI arguments (init kwargs) - Highest priority
2. Environment variables - CI/CD configuration
3. .env file (via dotenv)
4. Config file (.ai_review/config.yml)
5. Field defaults - Lowest priority

IMPORTANT: These tests define the EXPECTED behavior. Some tests may fail
with the current implementation, which confirms the bug we're fixing.

NOTE: To avoid token/API key validation interfering with priority tests,
we use:
- platform_provider=local (no platform token required)
- ai_provider=ollama OR dry_run=True (no AI API key required)
"""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import yaml

from ai_code_review.models.config import AIProvider, Config, PlatformProvider

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


# =============================================================================
# BYPASS_VALIDATION: Used in tests to avoid token/API key validation errors
# so we can focus on testing configuration priority logic.
#
# - ai_provider=OLLAMA: Local provider, no AI_API_KEY required
# - platform_provider=LOCAL: Local mode, no GITLAB_TOKEN/GITHUB_TOKEN required
#
# Without this, tests would fail with validation errors before reaching the
# priority assertions we actually want to test.
# =============================================================================
BYPASS_VALIDATION = {
    "platform_provider": PlatformProvider.LOCAL,
    "ai_provider": AIProvider.OLLAMA,
}


class TestConfigDefaults:
    """Test that field defaults are used when no other source provides values."""

    def test_defaults_used_when_nothing_set(self) -> None:
        """Field defaults should be used when no other source provides value."""
        # Use ollama + local to bypass token/api key validation
        config = Config(**BYPASS_VALIDATION)

        # Verify defaults for fields NOT set in BYPASS_VALIDATION
        assert config.temperature == 0.0
        assert config.max_tokens == 8000
        assert config.log_level == "INFO"
        assert config.dry_run is False
        assert config.gitlab_url == "https://gitlab.com"
        assert config.github_url == "https://api.github.com"

    def test_ai_provider_default_is_gemini(self) -> None:
        """Default AI provider should be Gemini when no validation constraints.

        Note: This test uses dry_run=True to allow Gemini without API key.
        """
        config = Config(
            platform_provider=PlatformProvider.LOCAL,
            dry_run=True,  # Allows cloud providers without API key
        )
        assert config.ai_provider == AIProvider.GEMINI


class TestConfigFileOverridesDefaults:
    """Test that config file values override field defaults.

    NOTE: These tests are SKIPPED because current implementation does NOT
    load config files in Config() constructor. Config files are only loaded
    via from_cli_args() which does manual merging.

    After refactoring with ConfigFileSettingsSource, these tests should PASS.
    """

    @pytest.fixture
    def config_dir(self, tmp_path: Path) -> Path:
        """Create .ai_review directory in temp path."""
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        return config_dir

    @pytest.fixture
    def in_temp_dir(
        self, tmp_path: Path, monkeypatch: MonkeyPatch
    ) -> Generator[Path, None, None]:
        """Change to temp directory for config file discovery."""
        monkeypatch.chdir(tmp_path)
        yield tmp_path

    def test_config_file_overrides_defaults(
        self,
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """Config file should override field defaults."""
        # Write config file with non-default values
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 1.5,  # Default is 0.0
                    "max_tokens": 4000,  # Default is 8000
                    "log_level": "DEBUG",  # Default is INFO
                    "platform_provider": "local",  # Avoid token validation
                    "ai_provider": "ollama",  # Avoid API key validation
                }
            )
        )

        config = Config()

        # Config file values should be used
        assert config.temperature == 1.5
        assert config.max_tokens == 4000
        assert config.log_level == "DEBUG"

    def test_partial_config_file(
        self,
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """Config file should only override specified values, rest use defaults."""
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 0.8,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        config = Config()

        # Config file value
        assert config.temperature == 0.8
        # Default values (not in config file)
        assert config.max_tokens == 8000
        assert config.log_level == "INFO"


class TestEnvOverridesConfigFile:
    """Test that environment variables override config file values."""

    @pytest.fixture
    def config_dir(self, tmp_path: Path) -> Path:
        """Create .ai_review directory in temp path."""
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        return config_dir

    @pytest.fixture
    def in_temp_dir(
        self, tmp_path: Path, monkeypatch: MonkeyPatch
    ) -> Generator[Path, None, None]:
        """Change to temp directory for config file discovery."""
        monkeypatch.chdir(tmp_path)
        yield tmp_path

    def test_env_overrides_config_file_ai_provider(
        self,
        temp_env: dict[str, str | None],
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """Environment variable should override config file for ai_provider.

        This test defines the EXPECTED behavior where env vars have higher
        priority than config file values.
        """
        # Write config file with ai_provider = gemini
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "ai_provider": "gemini",
                    "platform_provider": "local",
                    "dry_run": True,  # Avoid API key check for both providers
                }
            )
        )

        # Set env var to ollama - this should win
        temp_env["AI_PROVIDER"] = "ollama"

        config = Config()

        # Environment variable should win over config file
        assert config.ai_provider == AIProvider.OLLAMA

    def test_env_overrides_config_file_temperature(
        self,
        temp_env: dict[str, str | None],
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """Environment variable should override config file for temperature."""
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 0.5,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Set env var - this should win
        temp_env["TEMPERATURE"] = "0.9"

        config = Config()

        # Environment variable should win
        assert config.temperature == 0.9

    def test_env_overrides_config_file_mixed(
        self,
        temp_env: dict[str, str | None],
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """Env vars override only what they set, config file used for rest."""
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 0.5,
                    "max_tokens": 5000,
                    "log_level": "WARNING",
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Override only temperature via env
        temp_env["TEMPERATURE"] = "0.8"

        config = Config()

        # Env wins for temperature
        assert config.temperature == 0.8
        # Config file used for the rest
        assert config.max_tokens == 5000
        assert config.log_level == "WARNING"


class TestCliOverridesEnv:
    """Test that CLI arguments (init kwargs) override environment variables."""

    def test_cli_overrides_env_ai_provider(
        self,
        temp_env: dict[str, str | None],
    ) -> None:
        """CLI argument should override environment variable for ai_provider."""
        # Set env var to gemini
        temp_env["AI_PROVIDER"] = "gemini"

        # Pass CLI arg via constructor - ollama should win
        config = Config(
            ai_provider=AIProvider.OLLAMA,
            platform_provider=PlatformProvider.LOCAL,
        )

        # CLI wins
        assert config.ai_provider == AIProvider.OLLAMA

    def test_cli_overrides_env_temperature(
        self,
        temp_env: dict[str, str | None],
    ) -> None:
        """CLI argument should override environment variable for temperature."""
        temp_env["TEMPERATURE"] = "0.5"

        config = Config(
            temperature=1.0,
            **BYPASS_VALIDATION,
        )

        # CLI wins
        assert config.temperature == 1.0

    def test_cli_overrides_env_multiple(
        self,
        temp_env: dict[str, str | None],
    ) -> None:
        """CLI overrides only what is passed, env used for rest."""
        temp_env["TEMPERATURE"] = "0.5"
        temp_env["MAX_TOKENS"] = "6000"
        temp_env["LOG_LEVEL"] = "DEBUG"

        # Only override temperature via CLI
        config = Config(
            temperature=1.0,
            **BYPASS_VALIDATION,
        )

        # CLI wins for temperature
        assert config.temperature == 1.0
        # Env used for the rest
        assert config.max_tokens == 6000
        assert config.log_level == "DEBUG"


class TestCliOverridesConfigFile:
    """Test that CLI arguments override config file values."""

    @pytest.fixture
    def config_dir(self, tmp_path: Path) -> Path:
        """Create .ai_review directory in temp path."""
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        return config_dir

    @pytest.fixture
    def in_temp_dir(
        self, tmp_path: Path, monkeypatch: MonkeyPatch
    ) -> Generator[Path, None, None]:
        """Change to temp directory for config file discovery."""
        monkeypatch.chdir(tmp_path)
        yield tmp_path

    def test_cli_overrides_config_file(
        self,
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """CLI arguments should override config file values."""
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 0.5,
                    "max_tokens": 5000,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Pass CLI arg - this should win
        config = Config(temperature=1.5)

        # CLI wins for temperature
        assert config.temperature == 1.5
        # Config file used for max_tokens
        assert config.max_tokens == 5000


class TestFullPriorityChain:
    """Test complete priority chain with all sources."""

    @pytest.fixture
    def config_dir(self, tmp_path: Path) -> Path:
        """Create .ai_review directory in temp path."""
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        return config_dir

    @pytest.fixture
    def in_temp_dir(
        self, tmp_path: Path, monkeypatch: MonkeyPatch
    ) -> Generator[Path, None, None]:
        """Change to temp directory for config file discovery."""
        monkeypatch.chdir(tmp_path)
        yield tmp_path

    def test_full_priority_chain(
        self,
        temp_env: dict[str, str | None],
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """Test complete priority: CLI > Env > Config File > Defaults.

        This test sets up all sources and verifies each wins at its level.
        This is THE KEY TEST for verifying correct priority implementation.
        """
        # Config file sets several values
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 0.3,  # Will be overridden by env
                    "max_tokens": 5000,  # Will be overridden by env
                    "log_level": "WARNING",  # Will be used (no env, no CLI)
                    "max_files": 50,  # Will be used (no env, no CLI)
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Env overrides some config file values
        temp_env["TEMPERATURE"] = "0.6"  # Will be overridden by CLI
        temp_env["MAX_TOKENS"] = "6000"  # Will be used (no CLI) - THIS IS THE KEY TEST

        # CLI overrides temperature
        config = Config(temperature=1.0)

        # Verify priority chain
        assert config.temperature == 1.0  # CLI wins
        assert (
            config.max_tokens == 6000
        )  # Env should win over config file <- KEY ASSERTION
        assert config.log_level == "WARNING"  # Config file wins over default
        assert config.max_files == 50  # Config file wins over default
        # Something not set anywhere uses default
        assert config.dry_run is False  # Default

    def test_all_sources_same_field(
        self,
        temp_env: dict[str, str | None],
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """When all sources set the same field, CLI should win."""
        # Config file
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 0.3,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Env
        temp_env["TEMPERATURE"] = "0.6"

        # CLI
        config = Config(temperature=0.9)

        # CLI wins
        assert config.temperature == 0.9


class TestConfigIsolation:
    """Test that tests are properly isolated from environment."""

    def test_no_env_leakage(self) -> None:
        """Verify clean_config_environment fixture works.

        This test should never see real env vars because the autouse
        fixture cleans them before each test.
        """
        assert os.environ.get("GITLAB_TOKEN") is None
        assert os.environ.get("AI_API_KEY") is None
        assert os.environ.get("GITLAB_CI") is None
        assert os.environ.get("GITHUB_ACTIONS") is None

    def test_env_vars_dont_persist_between_tests_1(
        self,
        temp_env: dict[str, str | None],
    ) -> None:
        """First test sets env var."""
        temp_env["_TEST_ISOLATION_VAR"] = "test1"
        assert os.environ.get("_TEST_ISOLATION_VAR") == "test1"

    def test_env_vars_dont_persist_between_tests_2(self) -> None:
        """Second test should not see env var from first test."""
        assert os.environ.get("_TEST_ISOLATION_VAR") is None


class TestNoConfigFileFlag:
    """Test --no-config-file behavior."""

    @pytest.fixture
    def config_dir(self, tmp_path: Path) -> Path:
        """Create .ai_review directory in temp path."""
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        return config_dir

    @pytest.fixture
    def in_temp_dir(
        self, tmp_path: Path, monkeypatch: MonkeyPatch
    ) -> Generator[Path, None, None]:
        """Change to temp directory for config file discovery."""
        monkeypatch.chdir(tmp_path)
        yield tmp_path

    def test_no_config_file_ignores_config(
        self,
        config_dir: Path,
        in_temp_dir: Path,
    ) -> None:
        """When no_config_file=True, config file should be ignored."""
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 1.5,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Pass no_config_file=True - config file should be ignored
        config = Config(
            no_config_file=True,
            **BYPASS_VALIDATION,
        )

        # Should use default, not config file value
        assert config.temperature == 0.0  # Default


class TestExplicitConfigFile:
    """Test --config-file with explicit path."""

    def test_explicit_config_file_used(
        self,
        tmp_path: Path,
    ) -> None:
        """When config_file is specified, that file should be loaded."""
        # Create config file in non-standard location
        custom_config = tmp_path / "custom-config.yml"
        custom_config.write_text(
            yaml.dump(
                {
                    "temperature": 1.8,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        config = Config(config_file=str(custom_config))

        assert config.temperature == 1.8

    def test_explicit_config_file_not_found_raises(
        self,
        tmp_path: Path,
    ) -> None:
        """When explicit config_file doesn't exist, should raise error."""
        nonexistent = tmp_path / "does-not-exist.yml"

        with pytest.raises(ValueError, match="Config file not found"):
            Config(
                config_file=str(nonexistent),
                **BYPASS_VALIDATION,
            )


class TestConfigFileEnvVars:
    """Test CONFIG_FILE and NO_CONFIG_FILE environment variables.

    These tests verify that the config file bootstrap variables work correctly
    when set via environment variables (not just CLI arguments).
    """

    def test_config_file_env_var_loads_config(
        self,
        tmp_path: Path,
        monkeypatch: MonkeyPatch,
    ) -> None:
        """CONFIG_FILE env var should load the specified config file."""
        # Create custom config file
        custom_config = tmp_path / "custom.yml"
        custom_config.write_text(
            yaml.dump(
                {
                    "temperature": 0.77,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Set CONFIG_FILE env var
        monkeypatch.setenv("CONFIG_FILE", str(custom_config))

        config = Config()

        assert config.temperature == 0.77
        assert config.config_file == str(custom_config)

    def test_no_config_file_env_var_ignores_config(
        self,
        tmp_path: Path,
        monkeypatch: MonkeyPatch,
    ) -> None:
        """NO_CONFIG_FILE=true env var should ignore config files."""
        # Create config file in .ai_review directory
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        config_path = config_dir / "config.yml"
        config_path.write_text(
            yaml.dump(
                {
                    "temperature": 1.5,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Change to temp directory and set NO_CONFIG_FILE
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("NO_CONFIG_FILE", "true")

        config = Config(**BYPASS_VALIDATION)

        # Should use default, not config file value
        assert config.temperature == 0.0

    def test_cli_config_file_overrides_env_var(
        self,
        tmp_path: Path,
        monkeypatch: MonkeyPatch,
    ) -> None:
        """CLI config_file argument should override CONFIG_FILE env var."""
        # Create two config files with different temperatures
        env_config = tmp_path / "env.yml"
        env_config.write_text(
            yaml.dump(
                {
                    "temperature": 0.5,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        cli_config = tmp_path / "cli.yml"
        cli_config.write_text(
            yaml.dump(
                {
                    "temperature": 0.9,
                    "platform_provider": "local",
                    "ai_provider": "ollama",
                }
            )
        )

        # Set env var to one config, but pass different via CLI
        monkeypatch.setenv("CONFIG_FILE", str(env_config))

        config = Config(config_file=str(cli_config))

        # CLI should win (priority: CLI > Env)
        assert config.temperature == 0.9
        assert config.config_file == str(cli_config)

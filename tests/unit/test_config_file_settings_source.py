"""Tests for ConfigFileSettingsSource.

These tests verify the YAML config file loading source in isolation,
before integrating it with the main Config class.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import yaml
from pydantic import Field
from pydantic_settings import BaseSettings

from ai_code_review.models.settings_sources import (
    DEFAULT_CONFIG_PATH,
    ConfigFileSettingsSource,
)

if TYPE_CHECKING:
    from collections.abc import Generator

    from _pytest.monkeypatch import MonkeyPatch


class SimpleSettings(BaseSettings):
    """Simple settings class for testing the source."""

    name: str = Field(default="default_name")
    count: int = Field(default=0)
    enabled: bool = Field(default=False)
    temperature: float = Field(default=0.0)


class TestConfigFileSettingsSourceInit:
    """Test ConfigFileSettingsSource initialization."""

    def test_default_path(self) -> None:
        """Source should use default path when none specified."""
        source = ConfigFileSettingsSource(SimpleSettings)
        assert source._config_path == DEFAULT_CONFIG_PATH

    def test_custom_path_string(self, tmp_path: Path) -> None:
        """Source should accept string path."""
        custom_path = tmp_path / "custom.yml"
        source = ConfigFileSettingsSource(SimpleSettings, config_path=str(custom_path))
        assert source._config_path == custom_path

    def test_custom_path_pathlib(self, tmp_path: Path) -> None:
        """Source should accept Path object."""
        custom_path = tmp_path / "custom.yml"
        source = ConfigFileSettingsSource(SimpleSettings, config_path=custom_path)
        assert source._config_path == custom_path

    def test_require_exists_default_false(self) -> None:
        """require_exists should default to False."""
        source = ConfigFileSettingsSource(SimpleSettings)
        assert source._require_exists is False

    def test_require_exists_can_be_set(self) -> None:
        """require_exists should be settable to True."""
        source = ConfigFileSettingsSource(SimpleSettings, require_exists=True)
        assert source._require_exists is True


class TestConfigFileSettingsSourceLoading:
    """Test ConfigFileSettingsSource YAML loading."""

    @pytest.fixture
    def config_file(self, tmp_path: Path) -> Path:
        """Create a temp config file path."""
        return tmp_path / "config.yml"

    def test_load_valid_yaml(self, config_file: Path) -> None:
        """Should load valid YAML file correctly."""
        config_file.write_text(
            yaml.dump(
                {
                    "name": "test_name",
                    "count": 42,
                    "enabled": True,
                    "temperature": 0.7,
                }
            )
        )

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)
        data = source()

        assert data["name"] == "test_name"
        assert data["count"] == 42
        assert data["enabled"] is True
        assert data["temperature"] == 0.7

    def test_load_partial_yaml(self, config_file: Path) -> None:
        """Should load partial YAML (not all fields)."""
        config_file.write_text(yaml.dump({"name": "partial_test"}))

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)
        data = source()

        assert data["name"] == "partial_test"
        assert "count" not in data
        assert "enabled" not in data

    def test_load_empty_yaml(self, config_file: Path) -> None:
        """Should handle empty YAML file."""
        config_file.write_text("")

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)
        data = source()

        assert data == {}

    def test_load_yaml_with_null(self, config_file: Path) -> None:
        """Should handle YAML file with only null/comments."""
        config_file.write_text("# Just a comment\n---\n")

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)
        data = source()

        assert data == {}

    def test_missing_file_returns_empty_dict(self, tmp_path: Path) -> None:
        """Missing file should return empty dict when require_exists=False."""
        nonexistent = tmp_path / "does_not_exist.yml"

        source = ConfigFileSettingsSource(SimpleSettings, config_path=nonexistent)
        data = source()

        assert data == {}

    def test_missing_file_raises_when_required(self, tmp_path: Path) -> None:
        """Missing file should raise ValueError when require_exists=True."""
        nonexistent = tmp_path / "does_not_exist.yml"

        source = ConfigFileSettingsSource(
            SimpleSettings, config_path=nonexistent, require_exists=True
        )

        with pytest.raises(ValueError, match="Config file not found"):
            source()

    def test_invalid_yaml_syntax_raises(self, config_file: Path) -> None:
        """Invalid YAML syntax should raise ValueError."""
        config_file.write_text("invalid: yaml: syntax: [")

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)

        with pytest.raises(ValueError, match="Invalid YAML syntax"):
            source()

    def test_yaml_list_not_dict_raises(self, config_file: Path) -> None:
        """YAML file with list instead of dict should raise ValueError."""
        config_file.write_text("- item1\n- item2\n")

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)

        with pytest.raises(ValueError, match="must contain a YAML object"):
            source()

    def test_caching_prevents_multiple_reads(self, config_file: Path) -> None:
        """Source should cache YAML data after first read."""
        config_file.write_text(yaml.dump({"name": "cached"}))

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)

        # First call loads
        data1 = source()

        # Modify file
        config_file.write_text(yaml.dump({"name": "modified"}))

        # Second call should return cached data
        data2 = source()

        assert data1["name"] == "cached"
        assert data2["name"] == "cached"  # Still cached


class TestConfigFileSettingsSourceFieldValue:
    """Test get_field_value method."""

    @pytest.fixture
    def config_file(self, tmp_path: Path) -> Path:
        """Create a temp config file path."""
        return tmp_path / "config.yml"

    def test_get_field_value_existing(self, config_file: Path) -> None:
        """Should return value for existing field."""
        config_file.write_text(yaml.dump({"name": "test_value"}))

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)

        # Get the field info from the settings class
        field_info = SimpleSettings.model_fields["name"]
        value, key, is_complex = source.get_field_value(field_info, "name")

        assert value == "test_value"
        assert key == "name"
        assert is_complex is False

    def test_get_field_value_missing(self, config_file: Path) -> None:
        """Should return None for missing field."""
        config_file.write_text(yaml.dump({"other_field": "value"}))

        source = ConfigFileSettingsSource(SimpleSettings, config_path=config_file)

        field_info = SimpleSettings.model_fields["name"]
        value, key, is_complex = source.get_field_value(field_info, "name")

        assert value is None
        assert key == "name"
        assert is_complex is False


class TestConfigFileSettingsSourceIntegration:
    """Test ConfigFileSettingsSource integration with Pydantic Settings."""

    @pytest.fixture
    def in_temp_dir(
        self, tmp_path: Path, monkeypatch: MonkeyPatch
    ) -> Generator[Path, None, None]:
        """Change to temp directory."""
        monkeypatch.chdir(tmp_path)
        yield tmp_path

    def test_source_with_pydantic_settings(
        self, tmp_path: Path, in_temp_dir: Path
    ) -> None:
        """Source should work as a Pydantic settings source."""
        # Create config in default location
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        config_file = config_dir / "config.yml"
        config_file.write_text(yaml.dump({"name": "from_config", "count": 100}))

        # Create settings class that uses our source
        class TestSettings(BaseSettings):
            name: str = Field(default="default")
            count: int = Field(default=0)

            @classmethod
            def settings_customise_sources(
                cls,
                settings_cls: type[BaseSettings],
                init_settings: type,
                env_settings: type,
                dotenv_settings: type,
                file_secret_settings: type,
            ) -> tuple:
                return (
                    init_settings,
                    ConfigFileSettingsSource(settings_cls),
                )

        settings = TestSettings()

        assert settings.name == "from_config"
        assert settings.count == 100

    def test_init_overrides_config_file(
        self, tmp_path: Path, in_temp_dir: Path
    ) -> None:
        """Init kwargs should override config file values."""
        config_dir = tmp_path / ".ai_review"
        config_dir.mkdir()
        config_file = config_dir / "config.yml"
        config_file.write_text(yaml.dump({"name": "from_config", "count": 100}))

        class TestSettings(BaseSettings):
            name: str = Field(default="default")
            count: int = Field(default=0)

            @classmethod
            def settings_customise_sources(
                cls,
                settings_cls: type[BaseSettings],
                init_settings: type,
                env_settings: type,
                dotenv_settings: type,
                file_secret_settings: type,
            ) -> tuple:
                return (
                    init_settings,
                    ConfigFileSettingsSource(settings_cls),
                )

        # Override name via init
        settings = TestSettings(name="from_init")

        # Init wins
        assert settings.name == "from_init"
        # Config file used for count
        assert settings.count == 100


class TestConfigFileSettingsSourceRepr:
    """Test string representation."""

    def test_repr(self, tmp_path: Path) -> None:
        """Should have useful repr for debugging."""
        path = tmp_path / "test.yml"
        source = ConfigFileSettingsSource(
            SimpleSettings, config_path=path, require_exists=True
        )

        repr_str = repr(source)

        assert "ConfigFileSettingsSource" in repr_str
        assert str(path) in repr_str
        assert "require_exists=True" in repr_str

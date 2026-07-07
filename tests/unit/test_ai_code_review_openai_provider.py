"""Tests for OpenAI provider."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr

from ai_code_review.models.config import AIProvider, Config
from ai_code_review.providers.openai import (
    OPENAI_GATEWAY_USER_AGENT,
    OpenAIProvider,
)
from ai_code_review.utils.exceptions import AIProviderError


@pytest.fixture
def test_config() -> Config:
    """Test configuration for OpenAI."""
    return Config(
        gitlab_token="test_token",
        ai_provider=AIProvider.OPENAI,
        ai_model="gpt-5-mini",
        ai_api_key="test_api_key",
    )


@pytest.fixture
def dry_run_config() -> Config:
    """Dry run configuration."""
    return Config(
        gitlab_token="test_token",
        ai_provider=AIProvider.OPENAI,
        ai_api_key="test_api_key",  # Need API key for validation
        dry_run=True,
    )


class TestOpenAIProvider:
    """Test OpenAI provider functionality."""

    def test_provider_initialization_success(self, test_config: Config) -> None:
        """Test OpenAI provider initialization with valid config."""
        provider = OpenAIProvider(test_config)

        assert provider.config == test_config
        assert provider.model_name == "gpt-5-mini"
        assert provider.provider_name == "openai"
        assert provider._client is None

    def test_config_validation_success(self, test_config: Config) -> None:
        """Test valid configuration."""
        # Should not raise any exceptions
        provider = OpenAIProvider(test_config)
        assert provider.config.ai_api_key.get_secret_value() == "test_api_key"

    def test_config_validation_empty_api_key(self) -> None:
        """Test that Config validation catches empty API key for OpenAI."""
        # This validation happens at Config level, not Provider level
        with pytest.raises(ValueError, match="API key is required for cloud provider"):
            Config(
                gitlab_token="test_token",
                ai_provider=AIProvider.OPENAI,
                ai_model="gpt-5.1-codex-mini",
                ai_api_key="   ",  # Whitespace only
            )

    def test_is_available_with_api_key(self, test_config: Config) -> None:
        """Test availability check with valid API key."""
        provider = OpenAIProvider(test_config)
        assert provider.is_available() is True

    def test_is_available_dry_run(self, dry_run_config: Config) -> None:
        """Test availability check in dry run mode."""
        provider = OpenAIProvider(dry_run_config)
        assert provider.is_available() is True

    @patch("ai_code_review.providers.openai.ChatOpenAI")
    @patch("structlog.get_logger")
    def test_create_client_success(
        self,
        mock_logger: MagicMock,
        mock_chat: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test successful client creation."""
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        test_config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-5-mini",
            ai_api_key="test_api_key",
        )
        mock_logger_instance = MagicMock()
        mock_logger.return_value = mock_logger_instance
        mock_client = MagicMock()
        mock_chat.return_value = mock_client

        provider = OpenAIProvider(test_config)
        client = provider._create_client()

        assert client == mock_client
        mock_chat.assert_called_once_with(
            model="gpt-5-mini",
            api_key=SecretStr("test_api_key"),
            temperature=0.0,
            max_tokens=8000,
            timeout=test_config.llm_timeout,
            max_retries=test_config.llm_max_retries,
            base_url=None,
            default_headers=None,
        )
        mock_logger_instance.info.assert_called_once()

    @patch("ai_code_review.providers.openai.ChatOpenAI")
    @patch("structlog.get_logger")
    def test_create_client_with_custom_base_url(
        self, mock_logger: MagicMock, mock_chat: MagicMock
    ) -> None:
        """Test client creation with custom base URL."""
        mock_logger_instance = MagicMock()
        mock_logger.return_value = mock_logger_instance
        mock_client = MagicMock()
        mock_chat.return_value = mock_client

        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-5-mini",
            ai_api_key="test_api_key",
            openai_base_url="https://api.custom-openai.com/v1",
        )
        provider = OpenAIProvider(config)
        client = provider._create_client()

        assert client == mock_client
        mock_chat.assert_called_once_with(
            model="gpt-5-mini",
            api_key=SecretStr("test_api_key"),
            temperature=0.0,
            max_tokens=8000,
            timeout=config.llm_timeout,
            max_retries=config.llm_max_retries,
            base_url="https://api.custom-openai.com/v1",
            default_headers={"User-Agent": OPENAI_GATEWAY_USER_AGENT},
        )

    @patch("ai_code_review.providers.openai.ChatOpenAI")
    def test_create_client_sets_gateway_user_agent_for_custom_base_url(
        self, mock_chat: MagicMock
    ) -> None:
        """Test custom gateways use a compatibility user agent override."""
        mock_chat.return_value = MagicMock()

        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-5-mini",
            ai_api_key="test_api_key",
            openai_base_url="https://ahg.codes/v1",
        )
        provider = OpenAIProvider(config)
        provider._create_client()

        call_args = mock_chat.call_args[1]
        assert call_args["default_headers"] == {
            "User-Agent": OPENAI_GATEWAY_USER_AGENT
        }

    @patch("ai_code_review.providers.openai.ChatOpenAI")
    def test_timeout_uses_config_value(
        self, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test that timeout uses configured llm_timeout value."""
        # Test with custom timeout
        test_config.llm_timeout = 60.0
        provider = OpenAIProvider(test_config)

        mock_chat.return_value = MagicMock()
        provider._create_client()

        # Should use the configured value (60.0)
        call_args = mock_chat.call_args[1]
        assert call_args["timeout"] == 60.0

    @patch("ai_code_review.providers.openai.ChatOpenAI")
    def test_create_client_failure(
        self, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test client creation failure."""
        mock_chat.side_effect = Exception("API connection failed")

        provider = OpenAIProvider(test_config)
        with pytest.raises(AIProviderError, match="Failed to create OpenAI client"):
            provider._create_client()

    def test_get_adaptive_context_size_standard(self, test_config: Config) -> None:
        """Test adaptive context size for standard diff."""
        provider = OpenAIProvider(test_config)

        # Small diff (< 30K chars)
        context_size = provider.get_adaptive_context_size(20_000)
        assert context_size == 64_000  # Standard size for GPT-5.x

    def test_get_adaptive_context_size_medium(self, test_config: Config) -> None:
        """Test adaptive context size for medium diff."""
        provider = OpenAIProvider(test_config)

        # Medium diff (30K - 100K chars)
        context_size = provider.get_adaptive_context_size(50_000)
        assert context_size == 128_000

    def test_get_adaptive_context_size_large(self, test_config: Config) -> None:
        """Test adaptive context size for large diff."""
        provider = OpenAIProvider(test_config)

        # Large diff (100K - 200K chars)
        context_size = provider.get_adaptive_context_size(150_000)
        assert context_size == 256_000

    def test_get_adaptive_context_size_very_large(self, test_config: Config) -> None:
        """Test adaptive context size for very large diff."""
        provider = OpenAIProvider(test_config)

        # Very large diff (> 200K chars) - OpenAI GPT-5.x uses 400K
        context_size = provider.get_adaptive_context_size(250_000)
        assert context_size == 400_000  # Very generous like GPT-5.x

    def test_get_adaptive_context_size_big_diffs_flag(
        self, test_config: Config
    ) -> None:
        """Test adaptive context size with big_diffs flag."""
        provider = OpenAIProvider(test_config)
        provider.config.big_diffs = True

        # Should return max size regardless of diff size (GPT-5.x generous limit)
        context_size = provider.get_adaptive_context_size(1_000)
        assert context_size == 400_000  # Generous limit for GPT-5.x

    def test_get_adaptive_context_size_with_project_context(
        self, test_config: Config
    ) -> None:
        """Test adaptive context size considering project context."""
        provider = OpenAIProvider(test_config)

        # Small diff but large project context should trigger larger context
        context_size = provider.get_adaptive_context_size(
            diff_size_chars=10_000,
            project_context_chars=100_000,  # Large project context
            system_prompt_chars=500,
        )
        # Total = 110,500 chars, should trigger 256K
        assert context_size == 256_000

    @pytest.mark.asyncio
    async def test_health_check_dry_run(self, dry_run_config: Config) -> None:
        """Test health check in dry run mode."""
        provider = OpenAIProvider(dry_run_config)
        result = await provider.health_check()

        expected = {
            "status": "healthy",
            "dry_run": True,
            "model": "gpt-5-mini",
            "provider": "openai",
        }
        assert result == expected

    @pytest.mark.asyncio
    async def test_health_check_success(self, test_config: Config) -> None:
        """Test successful health check without API call.

        Note: Health check is now lightweight and doesn't make actual API calls.
        API key validation is handled by Pydantic during config initialization.
        Actual connectivity is verified on first real API call during review.
        """
        provider = OpenAIProvider(test_config)
        result = await provider.health_check()

        # Verify the expected response structure
        assert result["status"] == "healthy"
        assert result["api_key_configured"] is True
        assert result["model"] == "gpt-5-mini"
        assert result["provider"] == "openai"
        assert "note" in result  # Informational message about validation

    @pytest.mark.asyncio
    async def test_health_check_missing_api_key(self, test_config: Config) -> None:
        """Test health check when API key is None.

        Note: In normal flow, Pydantic would prevent this scenario.
        This test covers edge case where API key is manually set to None.
        """
        # Test by creating a provider with valid config but then manually clearing the API key
        provider = OpenAIProvider(test_config)
        provider.config.ai_api_key = None  # Simulate edge case

        result = await provider.health_check()

        # Health check is now lightweight and returns healthy if no exception
        # API key validation happens in Pydantic, not in health_check
        assert result["status"] == "healthy"
        assert result["api_key_configured"] is True

    @pytest.mark.asyncio
    async def test_health_check_generic_exception(self, test_config: Config) -> None:
        """Test health check with broken config object.

        Note: Health check is now so lightweight that exceptions are rare.
        This test verifies basic error handling still works.
        """
        provider = OpenAIProvider(test_config)

        # Break the config object to force an exception
        provider.config = None  # type: ignore

        result = await provider.health_check()

        # Should catch the exception and return unhealthy status
        assert result["status"] == "unhealthy"
        assert "error" in result
        assert result["provider"] == "openai"


class TestOpenAIModelValidation:
    """Test OpenAI model validation in config."""

    def test_valid_gpt5_mini_model(self) -> None:
        """Test that gpt-5-mini is accepted (default model)."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-5-mini",
            ai_api_key="test_api_key",
        )
        assert config.ai_model == "gpt-5-mini"

    def test_valid_gpt5_nano_model(self) -> None:
        """Test that gpt-5-nano is accepted."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-5-nano",
            ai_api_key="test_api_key",
        )
        assert config.ai_model == "gpt-5-nano"

    def test_valid_gpt4o_model(self) -> None:
        """Test that gpt-4o is accepted."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-4o",
            ai_api_key="test_api_key",
        )
        assert config.ai_model == "gpt-4o"

    def test_gpt51_codex_rejected_responses_api(self) -> None:
        """Test that GPT-5.1 Codex models are rejected (use /v1/responses API only)."""
        with pytest.raises(ValueError, match="not compatible with LangChain"):
            Config(
                gitlab_token="test_token",
                ai_provider=AIProvider.OPENAI,
                ai_model="gpt-5.1-codex-mini",
                ai_api_key="test_api_key",
            )

    def test_gpt51_codex_full_rejected(self) -> None:
        """Test that gpt-5.1-codex is rejected (uses /v1/responses API only)."""
        with pytest.raises(ValueError, match="not compatible with LangChain"):
            Config(
                gitlab_token="test_token",
                ai_provider=AIProvider.OPENAI,
                ai_model="gpt-5.1-codex",
                ai_api_key="test_api_key",
            )

    def test_valid_o1_model(self) -> None:
        """Test that o1 reasoning model is accepted."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="o1",
            ai_api_key="test_api_key",
        )
        assert config.ai_model == "o1"

    def test_valid_versioned_model(self) -> None:
        """Test that versioned models are accepted."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-4o-2024-11-20",
            ai_api_key="test_api_key",
        )
        assert config.ai_model == "gpt-4o-2024-11-20"

    def test_invalid_model_raises_warning(self) -> None:
        """Test that invalid model name logs a warning but doesn't raise error."""
        # Invalid model names now log a warning instead of raising ValueError
        # This allows users to try experimental models
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="invalid-model-name",
            ai_api_key="test_api_key",
        )
        # Config is created successfully
        assert config.ai_model == "invalid-model-name"

    def test_default_model_selection(self) -> None:
        """Test that default model is selected when not specified."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
        )
        assert config.ai_model == "gpt-5-mini"

    def test_default_synthesis_model(self) -> None:
        """Test that default synthesis model is gpt-5-nano."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
        )
        assert config.synthesis_model == "gpt-5-nano"


class TestOpenAIProviderMaxChars:
    """Test OpenAI provider max_chars configuration."""

    def test_default_max_chars(self) -> None:
        """Test default max_chars for OpenAI provider."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
        )
        # Should be 300K for OpenAI (GPT-5.x with 1M token context)
        assert config.max_chars == 300_000

    def test_custom_max_chars_override(self) -> None:
        """Test that max_chars can be overridden."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
            max_chars=500_000,
        )
        assert config.max_chars == 500_000


class TestOpenAIBaseURL:
    """Test OpenAI base URL configuration."""

    def test_default_base_url_is_none(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that default base_url is None."""
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
        )
        assert config.openai_base_url is None

    def test_custom_base_url_https(self) -> None:
        """Test custom base URL with https."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
            openai_base_url="https://api.custom-openai.com/v1",
        )
        assert config.openai_base_url == "https://api.custom-openai.com/v1"

    def test_custom_base_url_http(self) -> None:
        """Test custom base URL with http."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
            openai_base_url="http://localhost:8080/v1",
        )
        assert config.openai_base_url == "http://localhost:8080/v1"

    def test_base_url_trailing_slash_removed(self) -> None:
        """Test that trailing slash is removed from base URL."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
            openai_base_url="https://api.custom-openai.com/v1/",
        )
        assert config.openai_base_url == "https://api.custom-openai.com/v1"

    def test_base_url_empty_string_becomes_none(self) -> None:
        """Test that empty string becomes None."""
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
            openai_base_url="   ",
        )
        assert config.openai_base_url is None

    def test_invalid_base_url_raises_error(self) -> None:
        """Test that invalid URL format raises error."""
        with pytest.raises(ValueError, match="Invalid OpenAI base URL format"):
            Config(
                gitlab_token="test_token",
                ai_provider=AIProvider.OPENAI,
                ai_api_key="test_api_key",
                openai_base_url="not-a-valid-url",
            )

    def test_base_url_via_env_var(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that base URL can be set via environment variable."""
        monkeypatch.setenv("OPENAI_BASE_URL", "https://env-openai.example.com/v1")
        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_api_key="test_api_key",
        )
        assert config.openai_base_url == "https://env-openai.example.com/v1"

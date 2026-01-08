"""Tests for Anthropic Vertex AI provider."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ai_code_review.models.config import AIProvider, Config
from ai_code_review.providers.anthropic_vertex import VertexAnthropicProvider
from ai_code_review.utils.exceptions import AIProviderError


@pytest.fixture
def test_config() -> Config:
    """Test configuration for Anthropic Vertex AI."""
    return Config(
        gitlab_token="test_token",
        ai_provider=AIProvider.ANTHROPIC_VERTEX,
        ai_model="claude-sonnet-4@20250514",
        ai_api_key="test_api_key",  # Still needed for pydantic validation
        vertex_project_id="test-project-123",
        vertex_location="us-central1",
    )


@pytest.fixture
def dry_run_config() -> Config:
    """Dry run configuration."""
    return Config(
        gitlab_token="test_token",
        ai_provider=AIProvider.ANTHROPIC_VERTEX,
        ai_model="claude-sonnet-4@20250514",
        ai_api_key="test_api_key",
        vertex_project_id="test-project-123",
        vertex_location="us-central1",
        dry_run=True,
    )


@pytest.fixture
def config_missing_project_id() -> Config:
    """Configuration missing vertex project ID."""
    return Config(
        gitlab_token="test_token",
        ai_provider=AIProvider.ANTHROPIC_VERTEX,
        ai_model="claude-sonnet-4@20250514",
        ai_api_key="test_api_key",
        # vertex_project_id is intentionally missing
        vertex_location="us-central1",
        dry_run=True,  # Enable dry_run to bypass vertex_project_id validation
    )


class TestVertexAnthropicProvider:
    """Test Anthropic Vertex AI provider functionality."""

    def test_provider_initialization_success(self, test_config: Config) -> None:
        """Test Vertex Anthropic provider initialization with valid config."""
        provider = VertexAnthropicProvider(test_config)

        assert provider.config == test_config
        assert provider.model_name == "claude-sonnet-4@20250514"
        assert provider.provider_name == "anthropic-vertex"
        assert provider._client is None

    def test_is_available_with_vertex_project_id(self, test_config: Config) -> None:
        """Test availability check with valid Vertex project ID."""
        provider = VertexAnthropicProvider(test_config)
        assert provider.is_available() is True

    def test_is_available_missing_project_id(
        self, config_missing_project_id: Config
    ) -> None:
        """Test availability check without Vertex project ID in dry run."""
        provider = VertexAnthropicProvider(config_missing_project_id)
        # In dry_run mode, should return True even without project ID
        assert provider.is_available() is True

        # Test without dry_run - manually set vertex_project_id to None to test is_available logic
        provider_copy = VertexAnthropicProvider(config_missing_project_id)
        provider_copy.config.dry_run = False  # Disable dry_run
        provider_copy.config.vertex_project_id = (
            None  # Force None to test is_available logic
        )

        # Now is_available should return False
        assert provider_copy.is_available() is False

    def test_is_available_dry_run(self, dry_run_config: Config) -> None:
        """Test availability check in dry run mode."""
        provider = VertexAnthropicProvider(dry_run_config)
        assert provider.is_available() is True

    @patch("langchain_google_vertexai.model_garden.ChatAnthropicVertex")
    @patch("structlog.get_logger")
    def test_create_client_success(
        self, mock_logger: MagicMock, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test successful client creation."""
        mock_logger_instance = MagicMock()
        mock_logger.return_value = mock_logger_instance
        mock_client = MagicMock()
        mock_chat.return_value = mock_client

        provider = VertexAnthropicProvider(test_config)
        client = provider._create_client()

        assert client == mock_client
        mock_chat.assert_called_once_with(
            model="claude-sonnet-4@20250514",
            project="test-project-123",
            location="us-central1",
            max_output_tokens=8000,
            temperature=0.0,
            timeout=test_config.llm_timeout,
            max_retries=test_config.llm_max_retries,
        )
        mock_logger_instance.info.assert_called_once()

    @patch("langchain_google_vertexai.model_garden.ChatAnthropicVertex")
    def test_create_client_missing_project_id(
        self, mock_chat: MagicMock, config_missing_project_id: Config
    ) -> None:
        """Test client creation failure when project ID is missing."""
        # Remove dry_run to test the validation
        config_missing_project_id.dry_run = False
        config_missing_project_id.vertex_project_id = None  # Explicitly set to None

        provider = VertexAnthropicProvider(config_missing_project_id)

        with pytest.raises(
            AIProviderError,
            match="Vertex AI project ID is required for Anthropic Vertex provider",
        ):
            provider._create_client()

    @patch("langchain_google_vertexai.model_garden.ChatAnthropicVertex")
    def test_create_client_failure(
        self, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test client creation failure."""
        mock_chat.side_effect = Exception("Vertex AI connection failed")

        provider = VertexAnthropicProvider(test_config)
        with pytest.raises(
            AIProviderError, match="Failed to create Anthropic Vertex AI client"
        ):
            provider._create_client()

    @pytest.mark.asyncio
    async def test_health_check_dry_run(self, dry_run_config: Config) -> None:
        """Test health check in dry run mode."""
        provider = VertexAnthropicProvider(dry_run_config)
        result = await provider.health_check()

        expected = {
            "status": "healthy",
            "dry_run": True,
            "model": "claude-sonnet-4@20250514",
            "provider": "anthropic-vertex",
        }
        assert result == expected

    @pytest.mark.asyncio
    async def test_health_check_missing_project_id(
        self, config_missing_project_id: Config
    ) -> None:
        """Test health check when Vertex project ID is missing."""
        # Test with dry_run disabled and no project ID
        config_missing_project_id.dry_run = False
        config_missing_project_id.vertex_project_id = None

        provider = VertexAnthropicProvider(config_missing_project_id)
        result = await provider.health_check()

        assert result["status"] == "unhealthy"
        assert "Missing Vertex AI project ID" in result["error"]
        assert result["provider"] == "anthropic-vertex"
        assert result["mode"] == "vertex_ai"

    @pytest.mark.asyncio
    @patch("langchain_google_vertexai.model_garden.ChatAnthropicVertex")
    async def test_health_check_api_success(
        self, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test successful health check with API call."""
        # Mock successful client creation and API call
        mock_client = AsyncMock()
        mock_chat.return_value = mock_client
        mock_client.ainvoke.return_value = "test response"

        provider = VertexAnthropicProvider(test_config)
        result = await provider.health_check()

        # Verify the expected response structure
        assert result["status"] == "healthy"
        assert result["authentication_configured"] is True
        assert result["api_connectivity"] is True
        assert result["model"] == "claude-sonnet-4@20250514"
        assert result["provider"] == "anthropic-vertex"
        assert result["mode"] == "vertex_ai"

        # Verify API call was made
        mock_client.ainvoke.assert_called_once()
        call_args = mock_client.ainvoke.call_args[0][0]
        assert len(call_args) == 1
        assert call_args[0].content == "test"

    @pytest.mark.asyncio
    @patch("langchain_google_vertexai.model_garden.ChatAnthropicVertex")
    async def test_health_check_api_connection_error(
        self, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test health check when API connection fails."""
        # Mock client creation but API call fails with connection error
        mock_client = AsyncMock()
        mock_chat.return_value = mock_client
        mock_client.ainvoke.side_effect = Exception("Connection error: network timeout")

        provider = VertexAnthropicProvider(test_config)
        result = await provider.health_check()

        assert result["status"] == "unhealthy"
        assert result["authentication_configured"] is True
        assert result["api_connectivity"] is False
        assert "Connection error" in result["error"]
        assert "gcloud auth application-default login" in result["suggestion"]
        assert result["provider"] == "anthropic-vertex"
        assert result["mode"] == "vertex_ai"
        assert result["project_id"] == "test-project-123"
        assert result["region"] == "us-central1"

    @pytest.mark.asyncio
    @patch("langchain_google_vertexai.model_garden.ChatAnthropicVertex")
    async def test_health_check_api_auth_error(
        self, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test health check when API authentication fails."""
        # Mock client creation but API call fails with auth error
        mock_client = AsyncMock()
        mock_chat.return_value = mock_client
        mock_client.ainvoke.side_effect = Exception(
            "Authentication failed: permission denied"
        )

        provider = VertexAnthropicProvider(test_config)
        result = await provider.health_check()

        assert result["status"] == "unhealthy"
        assert result["authentication_configured"] is True
        assert result["api_connectivity"] is False
        assert "Authentication failed" in result["error"]
        assert "gcloud auth application-default login" in result["suggestion"]
        assert "Vertex AI permissions" in result["suggestion"]
        assert result["provider"] == "anthropic-vertex"

    @pytest.mark.asyncio
    @patch("langchain_google_vertexai.model_garden.ChatAnthropicVertex")
    async def test_health_check_api_model_not_found(
        self, mock_chat: MagicMock, test_config: Config
    ) -> None:
        """Test health check when model is not found."""
        # Mock client creation but API call fails with model not found
        mock_client = AsyncMock()
        mock_chat.return_value = mock_client
        mock_client.ainvoke.side_effect = Exception("Model not found: invalid model")

        provider = VertexAnthropicProvider(test_config)
        result = await provider.health_check()

        assert result["status"] == "unhealthy"
        assert result["authentication_configured"] is True
        assert result["api_connectivity"] is False
        assert "Model not found" in result["error"]
        assert "Model 'claude-sonnet-4@20250514' not available" in result["suggestion"]
        assert result["provider"] == "anthropic-vertex"

    @pytest.mark.asyncio
    async def test_health_check_generic_exception(self, test_config: Config) -> None:
        """Test health check exception handling during API call."""
        provider = VertexAnthropicProvider(test_config)

        # Patch _create_client to throw an exception during client creation
        # This tests the exception handling in the health check method
        with patch.object(
            provider, "_create_client", side_effect=Exception("Test exception")
        ):
            result = await provider.health_check()

        # Should catch the exception and return unhealthy status
        assert result["status"] == "unhealthy"
        assert "error" in result
        assert result["provider"] == "anthropic-vertex"
        assert "Test exception" in result["error"]

    def test_timeout_uses_config_value(self, test_config: Config) -> None:
        """Test that timeout uses configured llm_timeout value."""
        # Test with custom timeout
        test_config.llm_timeout = 120.0

        with patch(
            "langchain_google_vertexai.model_garden.ChatAnthropicVertex"
        ) as mock_chat:
            mock_chat.return_value = MagicMock()
            provider = VertexAnthropicProvider(test_config)
            provider._create_client()

            # Should use the configured value (120.0)
            call_args = mock_chat.call_args[1]
            assert call_args["timeout"] == 120.0

    def test_adaptive_context_size_inherited(self, test_config: Config) -> None:
        """Test that adaptive context size functionality is inherited from parent."""
        provider = VertexAnthropicProvider(test_config)

        # Should inherit the same adaptive context size logic from AnthropicProvider
        context_size = provider.get_adaptive_context_size(20_000)
        assert context_size == 64_000  # Same as parent provider

        # Test large diff (should be capped at Anthropic's limit)
        context_size = provider.get_adaptive_context_size(350_000)
        assert context_size == 200_000  # Anthropic max is 200K

    def test_rate_limit_headers_inherited(self, test_config: Config) -> None:
        """Test that rate limit headers functionality is inherited from parent."""
        provider = VertexAnthropicProvider(test_config)

        # Should inherit the _log_rate_limit_headers method from parent
        assert hasattr(provider, "_log_rate_limit_headers")

        # Test with mock headers (functionality is inherited, just verify it doesn't crash)
        mock_headers = {
            "anthropic-ratelimit-requests-limit": "50",
            "anthropic-ratelimit-requests-remaining": "45",
        }

        with patch("structlog.get_logger") as mock_get_logger:
            mock_logger = MagicMock()
            mock_get_logger.return_value = mock_logger

            # Should not raise any exceptions
            provider._log_rate_limit_headers(mock_headers)

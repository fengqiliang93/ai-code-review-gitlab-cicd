"""Shared test fixtures for AI Code Review tests."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from unittest.mock import Mock

import pytest

from ai_code_review.models.config import Config

# =============================================================================
# COMPLETE LIST OF ENVIRONMENT VARIABLES USED BY CONFIG
# =============================================================================
# This list must be kept in sync with Config fields to ensure proper test isolation.
# When adding new Config fields that read from environment, add them here.
# =============================================================================

CONFIG_ENV_VARS = [
    # Platform tokens
    "GITLAB_TOKEN",
    "GITHUB_TOKEN",
    # Platform URLs
    "GITLAB_URL",
    "GITHUB_URL",
    # Platform selection
    "PLATFORM_PROVIDER",
    # AI provider configuration
    "AI_PROVIDER",
    "AI_MODEL",
    "AI_API_KEY",
    # Ollama specific
    "OLLAMA_BASE_URL",
    # Timeouts and retries
    "HTTP_TIMEOUT",
    "LLM_TIMEOUT",
    "LLM_MAX_RETRIES",
    "GEMINI_THINKING_BUDGET",
    # AI model parameters
    "TEMPERATURE",
    "MAX_TOKENS",
    "MAX_CHARS",
    "MAX_FILES",
    # Review context and synthesis
    "ENABLE_REVIEW_CONTEXT",
    "ENABLE_REVIEW_SYNTHESIS",
    "SYNTHESIS_MODEL",
    "SYNTHESIS_MAX_TOKENS",
    "MAX_COMMENTS_TO_FETCH",
    # SSL configuration
    "SSL_VERIFY",
    "SSL_CERT_PATH",
    "SSL_CERT_URL",
    "SSL_CERT_CACHE_DIR",
    # CI/CD variables (GitLab)
    "GITLAB_CI",
    "CI_PROJECT_PATH",
    "CI_MERGE_REQUEST_IID",
    "CI_SERVER_URL",
    "GITLAB_MR_IID",  # Legacy, maps to CI_MERGE_REQUEST_IID
    # CI/CD variables (GitHub)
    "GITHUB_ACTIONS",
    "GITHUB_REPOSITORY",
    "GITHUB_API_URL",
    # Project context features
    "ENABLE_PROJECT_CONTEXT",
    "PROJECT_CONTEXT_FILE",
    "TEAM_CONTEXT_FILE",
    "INCLUDE_MR_SUMMARY",
    "LANGUAGE_HINT",
    # Execution options
    "DRY_RUN",
    "BIG_DIFFS",
    "HEALTH_CHECK",
    "POST",
    "OUTPUT_FILE",
    "LOG_LEVEL",
    # Local mode
    "TARGET_BRANCH",
    "REPOSITORY_PATH",
    "PULL_REQUEST_NUMBER",
    "SERVER_URL",
    # Config file control
    "NO_CONFIG_FILE",
    "CONFIG_FILE",
    # File filtering
    "EXCLUDE_PATTERNS",
    "DIFF_DOWNLOAD_TIMEOUT",
]


def create_gitpython_mock() -> Mock:
    """Create a complete GitPython mock for CI compatibility.

    This function creates a mock git module to prevent GitPython
    from trying to find the git binary during imports. This is
    essential for CI environments that don't have git installed.

    Returns:
        Mock: Configured git mock with necessary exceptions and classes
    """
    git_mock = Mock()
    git_mock.GitCommandError = type("GitCommandError", (Exception,), {})
    git_mock.InvalidGitRepositoryError = type(
        "InvalidGitRepositoryError", (Exception,), {}
    )
    git_mock.Repo = Mock
    return git_mock


@pytest.fixture(autouse=True)
def clean_config_environment(
    request: pytest.FixtureRequest,
) -> Generator[None, None, None]:
    """Clean ALL config-related environment variables before and after each test.

    This fixture runs automatically for ALL tests (autouse=True).
    It ensures complete isolation between tests regardless of:
    - Local .env files
    - Manually set environment variables
    - CI/CD environment (GitLab CI, GitHub Actions)

    Tests can use the @pytest.mark.allow_env_file marker to allow .env file loading.

    Args:
        request: pytest fixture request for accessing markers
    """
    # Check if test allows .env file loading
    allow_env_file = request.node.get_closest_marker("allow_env_file") is not None

    # Store original values for ALL config-related env vars
    original_env: dict[str, str | None] = {}
    for var in CONFIG_ENV_VARS:
        original_env[var] = os.environ.get(var)
        # Remove from environment
        os.environ.pop(var, None)

    # Also patch the model_config to prevent .env file loading during tests (unless allowed)
    original_model_config = None
    if not allow_env_file:
        original_model_config = Config.model_config.copy()

        # Disable .env file loading for tests
        Config.model_config = {
            **original_model_config,
            "env_file": None,  # Disable .env file loading
        }

    try:
        yield
    finally:
        # Restore original environment
        for var, value in original_env.items():
            if value is not None:
                os.environ[var] = value
            else:
                os.environ.pop(var, None)

        # Restore original model config if it was changed
        if original_model_config is not None:
            Config.model_config = original_model_config


@pytest.fixture
def temp_env() -> Generator[dict[str, str | None], None, None]:
    """Fixture to temporarily set environment variables for a test.

    This fixture provides a dict-like interface to set environment variables
    that will be automatically cleaned up after the test.

    Usage:
        def test_env_override(temp_env):
            temp_env["AI_PROVIDER"] = "anthropic"
            temp_env["GITLAB_TOKEN"] = "test-token"
            config = Config(platform_provider="local")
            assert config.ai_provider == AIProvider.ANTHROPIC

        def test_env_unset(temp_env):
            temp_env["SOME_VAR"] = None  # Explicitly unset

    Yields:
        dict-like object that sets env vars on assignment
    """
    original: dict[str, str | None] = {}

    class EnvSetter(dict):  # type: ignore[type-arg]
        """Dict-like object that sets environment variables on assignment."""

        def __setitem__(self, key: str, value: str | None) -> None:
            # Save original value only once per key
            if key not in original:
                original[key] = os.environ.get(key)
            # Set or unset the environment variable
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
            super().__setitem__(key, value)

    env_setter = EnvSetter()
    yield env_setter

    # Restore all modified variables
    for key, orig_value in original.items():
        if orig_value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = orig_value


@pytest.fixture
def chdir_tmp(tmp_path: Path):
    """Change to temporary directory and restore on cleanup.

    This fixture handles the common pattern of temporarily changing
    the working directory for tests that need to work with files
    relative to the current directory.

    Args:
        tmp_path: pytest temporary directory fixture

    Yields:
        Path: The temporary directory path
    """
    original_dir = os.getcwd()
    os.chdir(str(tmp_path))
    try:
        yield tmp_path
    finally:
        os.chdir(original_dir)


# ===== Configuration Fixtures =====
# These fixtures provide common test configurations to reduce duplication


@pytest.fixture
def ollama_config() -> Config:
    """Create a test config for Ollama provider.

    Returns:
        Config: Configuration with Ollama provider and test values
    """
    return Config(
        gitlab_token="dummy",
        ai_provider="ollama",
        dry_run=True,
        ollama_base_url="http://localhost:11434",
    )


@pytest.fixture
def anthropic_config() -> Config:
    """Create a test config for Anthropic provider.

    Returns:
        Config: Configuration with Anthropic provider and test values
    """
    return Config(
        gitlab_token="dummy",
        ai_provider="anthropic",
        dry_run=True,
        ai_api_key="test_key",
    )


@pytest.fixture
def gemini_config() -> Config:
    """Create a test config for Gemini provider.

    Returns:
        Config: Configuration with Gemini provider and test values
    """
    return Config(
        gitlab_token="dummy",
        ai_provider="gemini",
        dry_run=True,
        ai_api_key="test_key",
    )


@pytest.fixture
def basic_config() -> Config:
    """Create a basic test config with minimal required fields.

    Returns:
        Config: Basic configuration for testing
    """
    return Config(
        gitlab_token="dummy",
        ai_provider="ollama",
        dry_run=True,
    )


@pytest.fixture
def github_config() -> Config:
    """Create a test config with GitHub tokens.

    Returns:
        Config: Configuration with both GitLab and GitHub tokens
    """
    return Config(
        gitlab_token="dummy",
        github_token="dummy",
        ai_provider="ollama",
        dry_run=True,
    )

"""Tests for validation error sanitization."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from ai_code_review.utils.validation import sanitize_validation_error


class MockConfig(BaseModel):
    """Mock config with sensitive fields for testing."""

    gitlab_token: str | None = Field(default=None)
    github_token: str | None = Field(default=None)
    ai_api_key: str | None = Field(default=None)
    non_sensitive: str | None = Field(default=None)

    @field_validator("gitlab_token")
    @classmethod
    def validate_gitlab_token(cls, v: str | None) -> str | None:
        """Validate GitLab token format."""
        if v and not v.startswith("glpat-"):
            raise ValueError("Invalid GitLab token format")
        return v

    @field_validator("github_token")
    @classmethod
    def validate_github_token(cls, v: str | None) -> str | None:
        """Validate GitHub token format."""
        if v and not v.startswith(("ghp_", "github_pat_")):
            raise ValueError("Invalid GitHub token format")
        return v


def test_sanitize_validation_error_hides_sensitive_token():
    """Test that sensitive token values are hidden in validation errors."""
    # Trigger validation error with sensitive field
    with pytest.raises(ValidationError) as exc_info:
        MockConfig(gitlab_token="invalid_secret_token_xyz123")

    error = exc_info.value
    sanitized = sanitize_validation_error(error)

    # Assert token value is redacted
    assert "[REDACTED]" in sanitized
    assert "invalid_secret_token_xyz123" not in sanitized

    # Assert error message is still present
    assert "Invalid GitLab token format" in sanitized
    assert "gitlab_token" in sanitized


def test_sanitize_validation_error_hides_github_token():
    """Test that GitHub token values are hidden in validation errors."""
    with pytest.raises(ValidationError) as exc_info:
        MockConfig(github_token="invalid_github_secret_abc456")

    error = exc_info.value
    sanitized = sanitize_validation_error(error)

    # Assert token value is redacted
    assert "[REDACTED]" in sanitized
    assert "invalid_github_secret_abc456" not in sanitized

    # Assert error message is still present
    assert "Invalid GitHub token format" in sanitized
    assert "github_token" in sanitized


def test_sanitize_validation_error_shows_non_sensitive_values():
    """Test that non-sensitive field values are still shown."""

    class NonSensitiveConfig(BaseModel):
        """Config with non-sensitive field."""

        username: str = Field(min_length=5)

    with pytest.raises(ValidationError) as exc_info:
        NonSensitiveConfig(username="abc")

    error = exc_info.value
    sanitized = sanitize_validation_error(error)

    # Non-sensitive values should still be shown
    assert "abc" in sanitized or "input_value" in sanitized
    # Should not be redacted since it's not a sensitive field
    assert "[REDACTED]" not in sanitized or "username" not in sanitized


def test_sanitize_validation_error_multiple_errors():
    """Test sanitization with multiple validation errors."""
    with pytest.raises(ValidationError) as exc_info:
        MockConfig(
            gitlab_token="invalid_gitlab_token",
            github_token="invalid_github_token",
        )

    error = exc_info.value
    sanitized = sanitize_validation_error(error)

    # Both should be redacted
    assert sanitized.count("[REDACTED]") >= 2
    assert "invalid_gitlab_token" not in sanitized
    assert "invalid_github_token" not in sanitized

    # Error messages should be present
    assert "gitlab_token" in sanitized or "github_token" in sanitized


def test_sanitize_validation_error_preserves_error_structure():
    """Test that sanitization preserves error structure and readability."""
    with pytest.raises(ValidationError) as exc_info:
        MockConfig(gitlab_token="secret123")

    error = exc_info.value
    sanitized = sanitize_validation_error(error)

    # Should contain key elements
    assert "validation error" in sanitized.lower()
    assert "Config" in sanitized
    assert "gitlab_token" in sanitized

    # Should be multi-line for readability
    assert "\n" in sanitized
    lines = sanitized.split("\n")
    assert len(lines) >= 3  # At least: header, field, message


def test_sanitize_validation_error_handles_root_validator_with_secrets():
    """
    Test that root/model validator errors with full config dict are sanitized.

    CRITICAL: This test verifies the fix for a security issue where model_validator
    errors (with empty loc) would expose the entire configuration dictionary
    including unmasked secrets.
    """

    class ConfigWithRootValidator(BaseModel):
        """Config with a root validator that might fail."""

        api_key: str
        username: str

        @model_validator(mode="before")  # type: ignore[misc]
        @classmethod
        def validate_combination(cls, values: dict[str, str]) -> dict[str, str]:
            """Root validator that checks the combination of fields."""
            if values.get("username") == "admin" and values.get("api_key"):
                raise ValueError("Admin users cannot use API keys for security reasons")
            return values

    # Trigger a root validator error with sensitive data in the input dict
    with pytest.raises(ValidationError) as exc_info:
        ConfigWithRootValidator(username="admin", api_key="secret_api_key_12345")

    error = exc_info.value
    sanitized = sanitize_validation_error(error, sensitive_fields={"api_key"})

    # CRITICAL: The secret API key should NOT appear in the sanitized output
    assert "secret_api_key_12345" not in sanitized
    assert "[REDACTED_ROOT_CONFIG]" in sanitized

    # Error message should still be present
    assert "Admin users cannot use API keys" in sanitized


def test_sanitize_validation_error_root_validator_without_secrets():
    """Test that root validator errors without secrets are shown normally."""

    class ConfigWithRootValidator(BaseModel):
        """Config with a root validator that validates non-sensitive fields."""

        port: int
        host: str

        @model_validator(mode="before")  # type: ignore[misc]
        @classmethod
        def validate_combination(
            cls, values: dict[str, str | int]
        ) -> dict[str, str | int]:
            """Root validator that checks non-sensitive combination."""
            if values.get("host") == "localhost" and values.get("port") == 80:
                raise ValueError("Port 80 is reserved on localhost")
            return values

    with pytest.raises(ValidationError) as exc_info:
        ConfigWithRootValidator(host="localhost", port=80)

    error = exc_info.value
    # Use sensitive_fields that don't match any keys in the dict
    sanitized = sanitize_validation_error(error, sensitive_fields={"api_key", "token"})

    # Non-sensitive data can be shown
    assert "localhost" in sanitized or "80" in sanitized
    # Should NOT be redacted since no sensitive fields are present
    assert "[REDACTED_ROOT_CONFIG]" not in sanitized

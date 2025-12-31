"""Unit tests for Config class."""

from __future__ import annotations

from unittest.mock import patch

from ai_code_review.models.config import (
    _DEFAULT_EXCLUDE_PATTERNS,
    PROVIDER_DEFAULT_MAX_CHARS,
    AIProvider,
    Config,
    PlatformProvider,
)


class TestConfigFromCliArgs:
    """Test Config.from_cli_args method with specific mapping scenarios."""

    def test_local_flag_mapping(self) -> None:
        """Test --local flag correctly sets platform_provider to LOCAL."""
        cli_args = {
            "local": True,
            "dry_run": True,
            "ai_provider": "ollama",
        }

        config = Config.from_cli_args(cli_args)

        assert config.platform_provider == PlatformProvider.LOCAL
        assert config.ai_provider == AIProvider.OLLAMA

    def test_no_file_filtering_mapping(self) -> None:
        """Test --no-file-filtering correctly results in empty exclude_patterns."""
        cli_args = {
            "no_file_filtering": True,
            "local": True,
            "ai_provider": "ollama",
        }

        config = Config.from_cli_args(cli_args)

        assert config.exclude_patterns == []

    def test_exclude_files_mapping(self) -> None:
        """Test --exclude-files correctly appends to default patterns."""
        cli_args = {
            "exclude_files": ("custom.txt", "another.log"),
            "local": True,
            "ai_provider": "ollama",
        }

        config = Config.from_cli_args(cli_args)

        expected_patterns = _DEFAULT_EXCLUDE_PATTERNS + ["custom.txt", "another.log"]
        assert config.exclude_patterns == expected_patterns

    def test_provider_without_model_sets_default(self) -> None:
        """Test --provider ollama without --model sets default Ollama model."""
        cli_args = {
            "ai_provider": "ollama",
            "local": True,
        }

        config = Config.from_cli_args(cli_args)

        assert config.ai_provider == AIProvider.OLLAMA
        assert config.ai_model == "qwen2.5-coder:14b"  # Default Ollama model

    def test_provider_with_model_overrides_default(self) -> None:
        """Test --provider and --model both specified uses custom model."""
        cli_args = {
            "ai_provider": "ollama",
            "ai_model": "custom-model",
            "local": True,
        }

        config = Config.from_cli_args(cli_args)

        assert config.ai_provider == AIProvider.OLLAMA
        assert config.ai_model == "custom-model"

    def test_no_mr_summary_flag_mapping(self) -> None:
        """Test --no-mr-summary correctly sets include_mr_summary to False."""
        cli_args = {
            "no_mr_summary": True,
            "local": True,
            "ai_provider": "ollama",
        }

        config = Config.from_cli_args(cli_args)

        assert config.include_mr_summary is False

    def test_direct_mappings(self) -> None:
        """Test fields with direct CLI name to config field mapping."""
        cli_args = {
            "post": True,
            "output_file": "/tmp/output.txt",
            "health_check": True,
            "local": True,
            "ai_provider": "ollama",
        }

        config = Config.from_cli_args(cli_args)

        assert config.post is True
        assert config.output_file == "/tmp/output.txt"
        assert config.health_check is True

    def test_cli_to_config_field_names(self) -> None:
        """Test CLI parameter names match Config field names directly."""
        cli_args = {
            "ai_provider": "ollama",  # matches Config.ai_provider (no auth required)
            "ai_model": "custom-model",  # matches Config.ai_model
            "ollama_base_url": "http://custom:11434",  # matches Config.ollama_base_url
            "local": True,  # special flag -> platform_provider = LOCAL
            "enable_project_context": True,  # matches Config.enable_project_context
            "project_context_file": "context.txt",  # matches Config.project_context_file
        }

        config = Config.from_cli_args(cli_args)

        assert config.ai_provider == AIProvider.OLLAMA
        assert config.ai_model == "custom-model"
        assert config.ollama_base_url == "http://custom:11434"
        assert config.platform_provider == PlatformProvider.LOCAL
        assert config.enable_project_context is True
        assert config.project_context_file == "context.txt"

    def test_enum_conversion(self) -> None:
        """Test string CLI args are properly converted to enums."""
        cli_args = {
            "ai_provider": "ollama",  # string -> AIProvider (no auth required)
            "local": True,  # local platform (no auth required)
        }

        config = Config.from_cli_args(cli_args)

        assert config.ai_provider == AIProvider.OLLAMA
        assert config.platform_provider == PlatformProvider.LOCAL
        assert isinstance(config.ai_provider, AIProvider)
        assert isinstance(config.platform_provider, PlatformProvider)

    def test_special_case_precedence(self) -> None:
        """Test special cases override mapped values correctly."""
        cli_args = {
            "platform_provider": "github",  # Would normally set platform_provider
            "local": True,  # But --local should override to LOCAL
            "ai_provider": "ollama",
        }

        config = Config.from_cli_args(cli_args)

        # local flag should take precedence
        assert config.platform_provider == PlatformProvider.LOCAL

    def test_empty_cli_args(self) -> None:
        """Test empty CLI args uses all defaults.

        Uses whitelist approach for environment isolation - more maintainable
        than blacklisting specific variables as new providers are added.
        """
        cli_args: dict[str, any] = {}

        # Whitelist: explicitly specify only required variables
        # This is more maintainable than blacklisting provider-specific vars
        clean_env = {
            "AI_API_KEY": "fake_api_key_for_testing",
            "GITLAB_TOKEN": "fake_gitlab_token",
        }

        with patch.dict("os.environ", clean_env, clear=True):
            config = Config.from_cli_args(cli_args)

            # Should use defaults
            assert config.platform_provider == PlatformProvider.GITLAB
            assert config.ai_provider == AIProvider.GEMINI
            assert config.exclude_patterns == _DEFAULT_EXCLUDE_PATTERNS
            assert config.include_mr_summary is True


class TestAdaptiveMaxChars:
    """Test adaptive max_chars based on AI provider."""

    def test_adaptive_max_chars_gemini(self) -> None:
        """Test that Gemini gets 200K max_chars by default."""
        with patch.dict(
            "os.environ",
            {
                "AI_API_KEY": "fake_api_key",
                "GITLAB_TOKEN": "fake_token",
            },
        ):
            config = Config(ai_provider=AIProvider.GEMINI)
            assert config.max_chars == 350_000

    def test_adaptive_max_chars_anthropic(self) -> None:
        """Test that Anthropic gets 150K max_chars by default."""
        with patch.dict(
            "os.environ",
            {
                "AI_API_KEY": "fake_api_key",
                "GITLAB_TOKEN": "fake_token",
            },
        ):
            config = Config(
                ai_provider=AIProvider.ANTHROPIC,
            )
            assert config.max_chars == 150_000

    def test_adaptive_max_chars_ollama(self) -> None:
        """Test that Ollama gets 50K max_chars by default."""
        with patch.dict(
            "os.environ",
            {
                "GITLAB_TOKEN": "fake_token",
            },
        ):
            config = Config(
                ai_provider=AIProvider.OLLAMA,
                ollama_base_url="http://localhost:11434",
            )
            assert config.max_chars == 50_000

    def test_adaptive_max_chars_openai(self) -> None:
        """Test that OpenAI gets 300K max_chars by default (GPT-5.x with 1M context)."""
        with patch.dict(
            "os.environ",
            {
                "AI_API_KEY": "fake_api_key",
                "GITLAB_TOKEN": "fake_token",
            },
        ):
            config = Config(
                ai_provider=AIProvider.OPENAI,
            )
            assert config.max_chars == 300_000

    def test_explicit_max_chars_override(self) -> None:
        """Test that explicit max_chars overrides adaptive defaults."""
        with patch.dict(
            "os.environ",
            {
                "AI_API_KEY": "fake_api_key",
                "GITLAB_TOKEN": "fake_token",
            },
        ):
            config = Config(
                ai_provider=AIProvider.GEMINI,
                max_chars=120_000,
            )
            assert config.max_chars == 120_000

    def test_adaptive_max_chars_all_providers(self) -> None:
        """Test that all providers have appropriate defaults."""
        for provider, expected_max_chars in PROVIDER_DEFAULT_MAX_CHARS.items():
            with patch.dict(
                "os.environ",
                {
                    "AI_API_KEY": "fake_api_key",
                    "GITLAB_TOKEN": "fake_token",
                },
            ):
                if provider == AIProvider.OLLAMA:
                    config = Config(
                        ai_provider=provider,
                        ollama_base_url="http://localhost:11434",
                    )
                else:
                    config = Config(ai_provider=provider)

                assert config.max_chars == expected_max_chars


class TestNestedEnvVars:
    """Test nested environment variables with env_nested_delimiter."""

    # Base environment for tests (local platform + ollama to avoid token requirements)
    BASE_ENV = {
        "AI_PROVIDER": "ollama",
        "PLATFORM_PROVIDER": "local",
    }

    def test_skip_review_enabled_from_env(self) -> None:
        """Test SKIP_REVIEW__ENABLED env var correctly sets skip_review.enabled."""
        env = {**self.BASE_ENV, "SKIP_REVIEW__ENABLED": "false"}
        with patch.dict("os.environ", env, clear=True):
            config = Config()
            assert config.skip_review.enabled is False

    def test_skip_review_skip_draft_prs_from_env(self) -> None:
        """Test SKIP_REVIEW__SKIP_DRAFT_PRS env var correctly sets skip_review.skip_draft_prs."""
        env = {**self.BASE_ENV, "SKIP_REVIEW__SKIP_DRAFT_PRS": "false"}
        with patch.dict("os.environ", env, clear=True):
            config = Config()
            assert config.skip_review.skip_draft_prs is False

    def test_skip_review_skip_documentation_only_from_env(self) -> None:
        """Test SKIP_REVIEW__SKIP_DOCUMENTATION_ONLY env var enables documentation skipping."""
        env = {**self.BASE_ENV, "SKIP_REVIEW__SKIP_DOCUMENTATION_ONLY": "true"}
        with patch.dict("os.environ", env, clear=True):
            config = Config()
            assert config.skip_review.skip_documentation_only is True

    def test_multiple_nested_env_vars(self) -> None:
        """Test multiple nested env vars work together."""
        env = {
            **self.BASE_ENV,
            "SKIP_REVIEW__ENABLED": "true",
            "SKIP_REVIEW__SKIP_DRAFT_PRS": "false",
            "SKIP_REVIEW__SKIP_BOT_AUTHORS": "false",
            "SKIP_REVIEW__SKIP_DEPENDENCY_UPDATES": "false",
        }
        with patch.dict("os.environ", env, clear=True):
            config = Config()
            assert config.skip_review.enabled is True
            assert config.skip_review.skip_draft_prs is False
            assert config.skip_review.skip_bot_authors is False
            assert config.skip_review.skip_dependency_updates is False

    def test_nested_env_vars_default_values(self) -> None:
        """Test nested config has correct defaults when no env vars set."""
        with patch.dict("os.environ", self.BASE_ENV, clear=True):
            config = Config()
            # Verify defaults
            assert config.skip_review.enabled is True
            assert config.skip_review.skip_draft_prs is True
            assert config.skip_review.skip_bot_authors is True
            assert config.skip_review.skip_dependency_updates is True
            assert (
                config.skip_review.skip_documentation_only is False
            )  # Conservative default

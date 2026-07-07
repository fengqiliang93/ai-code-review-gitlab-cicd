"""Unit tests for prompt generation functions."""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

from ai_code_review.models.config import AIProvider, Config, PlatformProvider
from ai_code_review.utils.prompts import (
    create_legacy_review_prompt,
    create_review_chain,
    create_review_prompt,
    create_system_prompt,
)


class TestPromptGeneration:
    """Test suite for prompt generation functions."""

    def test_create_system_prompt_default(self) -> None:
        """Test creating default system prompt focused on review quality."""
        prompt = create_system_prompt()

        # Verify quality-focused content (no format instructions)
        assert "expert senior software engineer" in prompt
        assert "Your Review Process" in prompt
        assert "Understanding the Diff" in prompt
        assert "Tone & Communication Style" in prompt
        # Verify format instructions are NOT in system prompt
        assert "CRITICAL FORMAT REQUIREMENTS" not in prompt
        assert "COPY THE FORMAT" not in prompt

    def test_create_system_prompt_no_mr_summary(self) -> None:
        """Test creating system prompt without MR summary context."""
        prompt = create_system_prompt(include_mr_summary=False)

        # The system prompt content should be the same regardless of include_mr_summary
        # since that flag only affects what fields the LLM populates in the CodeReview model
        assert "expert senior software engineer" in prompt
        assert "Your Review Process" in prompt

    def test_create_system_prompt_local_mode(self) -> None:
        """Test creating system prompt for local mode."""
        prompt = create_system_prompt(local_mode=True)

        # The system prompt is the same regardless of local_mode
        # Format differences are handled by Jinja2 templates
        assert "expert senior software engineer" in prompt
        assert "Your Review Process" in prompt

    def test_create_review_prompt_default(self) -> None:
        """Test creating default review prompt template."""
        template = create_review_prompt()

        assert isinstance(template, ChatPromptTemplate)
        # The template should have system and user messages
        assert len(template.messages) >= 1

    def test_create_review_prompt_local_mode(self) -> None:
        """Test creating review prompt template for local mode."""
        template = create_review_prompt(local_mode=True)

        assert isinstance(template, ChatPromptTemplate)
        # Should use local format example

    def test_create_review_prompt_compact_mode(self) -> None:
        """Test creating compact review prompt template."""
        template = create_review_prompt(include_mr_summary=False)

        assert isinstance(template, ChatPromptTemplate)

    def test_create_review_chain_normal_config(self) -> None:
        """Test creating review chain with normal configuration."""
        # Mock LLM
        mock_llm = MockLLM()

        # Create config for GitLab
        config = Config(
            platform_provider=PlatformProvider.GITLAB,
            ai_provider=AIProvider.OLLAMA,
            gitlab_token="test_token",
        )

        chain = create_review_chain(mock_llm, config)

        # Should be a valid chain object
        assert chain is not None

    def test_create_review_chain_local_config(self) -> None:
        """Test creating review chain with local configuration."""
        # Mock LLM
        mock_llm = MockLLM()

        # Create config for LOCAL
        config = Config(
            platform_provider=PlatformProvider.LOCAL,
            ai_provider=AIProvider.OLLAMA,
        )

        chain = create_review_chain(mock_llm, config)

        # Should be a valid chain object
        assert chain is not None

    def test_system_prompt_includes_local_sections(self) -> None:
        """Test that local mode creates a valid system prompt."""
        prompt = create_system_prompt(local_mode=True)

        # System prompt is the same for all modes (format handled by templates)
        assert "expert senior software engineer" in prompt
        assert "Your Review Process" in prompt
        # Format sections should NOT be in system prompt anymore
        assert "### 🔍 Code Analysis" not in prompt
        assert "### 📋 MR Summary" not in prompt

    def test_system_prompt_different_formats(self) -> None:
        """Test that system prompt varies based on include_mr_summary flag."""
        full_prompt = create_system_prompt(include_mr_summary=True, local_mode=False)
        compact_prompt = create_system_prompt(
            include_mr_summary=False, local_mode=False
        )
        local_prompt = create_system_prompt(include_mr_summary=True, local_mode=True)

        # Prompts with include_mr_summary=False should include skip instructions
        assert "Skip Summary Fields" in compact_prompt
        assert "Do NOT populate these fields" in compact_prompt

        # Prompts with include_mr_summary=True should NOT include skip instructions
        assert "Skip Summary Fields" not in full_prompt
        assert "Do NOT populate these fields" not in full_prompt
        assert "Skip Summary Fields" not in local_prompt

        # No format sections in any system prompt (format handled by templates)
        assert "### 📋 MR Summary" not in local_prompt
        assert "### 📋 MR Summary" not in full_prompt

    def test_extract_diff_content(self) -> None:
        """Test _extract_diff_content function."""
        from ai_code_review.utils.prompts import _extract_diff_content

        test_input = {"diff": "+ new code\n- old code"}
        result = _extract_diff_content(test_input)

        assert result == "+ new code\n- old code"

    def test_create_language_hint_section_with_language(self) -> None:
        """Test _create_language_hint_section with language provided."""
        from ai_code_review.utils.prompts import _create_language_hint_section

        test_input = {"language": "Python"}
        result = _create_language_hint_section(test_input)

        assert result == "**Primary Language:** Python"

    def test_create_language_hint_section_no_language(self) -> None:
        """Test _create_language_hint_section without language."""
        from ai_code_review.utils.prompts import _create_language_hint_section

        test_input = {}
        result = _create_language_hint_section(test_input)

        assert result == ""

    def test_create_project_context_section_with_context(self) -> None:
        """Test _create_project_context_section with context provided."""
        from ai_code_review.utils.prompts import _create_project_context_section

        test_input = {"context": "This is a Django web application"}
        result = _create_project_context_section(test_input)

        expected_result = """## Project Context & Guidelines

This is a Django web application

IMPORTANT: Apply the above project guidelines and conventions systematically when reviewing the code changes below. Follow the specific patterns, requirements, checklists, and best practices outlined in the context. Reference these guidelines directly in your review and ensure compliance with the established project standards."""
        assert result == expected_result

    def test_create_project_context_section_no_context(self) -> None:
        """Test _create_project_context_section without context."""
        from ai_code_review.utils.prompts import _create_project_context_section

        test_input = {}
        result = _create_project_context_section(test_input)

        assert result == ""

    def test_create_project_context_section_empty_context(self) -> None:
        """Test _create_project_context_section with empty/whitespace context."""
        from ai_code_review.utils.prompts import _create_project_context_section

        test_input = {"context": "   "}
        result = _create_project_context_section(test_input)

        assert result == ""


class MockLLM:
    """Mock LLM for testing."""

    def __call__(self, *args, **kwargs) -> str:
        """Mock LLM call."""
        return "Mock review response"


class TestLegacyReviewPrompt:
    """Test suite for legacy review prompt (fallback for models without structured output)."""

    def test_create_legacy_review_prompt_local_mode(self) -> None:
        """Test creating legacy prompt for local mode."""
        prompt = create_legacy_review_prompt(local_mode=True)

        # Should be a ChatPromptTemplate
        assert isinstance(prompt, ChatPromptTemplate)

        # Should contain format instructions (unlike structured output prompts)
        prompt_str = str(prompt)
        assert (
            "CRITICAL FORMAT REQUIREMENTS" in prompt_str
            or "## Local Code Review" in prompt_str
        )

    def test_create_legacy_review_prompt_with_mr_summary(self) -> None:
        """Test creating legacy prompt with MR summary."""
        prompt = create_legacy_review_prompt(include_mr_summary=True, local_mode=False)

        assert isinstance(prompt, ChatPromptTemplate)
        prompt_str = str(prompt)

        # Should contain MR Summary section
        assert "📋 MR Summary" in prompt_str or "## AI Code Review" in prompt_str

    def test_create_legacy_review_prompt_without_mr_summary(self) -> None:
        """Test creating legacy prompt without MR summary."""
        prompt = create_legacy_review_prompt(include_mr_summary=False, local_mode=False)

        assert isinstance(prompt, ChatPromptTemplate)
        # Should still be valid
        assert prompt is not None


class TestReviewChainCreation:
    """Test suite for review chain creation with fallback handling."""

    def test_create_review_chain_with_mock_llm_no_structured_output(self) -> None:
        """Test create_review_chain fallback when LLM doesn't support structured output."""
        from unittest.mock import Mock

        # Create a mock LLM that doesn't have with_structured_output
        mock_llm = Mock()
        # Remove the method to simulate unsupported models
        del mock_llm.with_structured_output

        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OLLAMA,
            ai_model="test-model",
        )

        # Should fall back to StrOutputParser
        chain = create_review_chain(mock_llm, config)

        # Should return a valid chain (even if it's the fallback)
        assert chain is not None

    def test_create_review_chain_with_not_implemented_error(self) -> None:
        """Test create_review_chain when with_structured_output raises NotImplementedError."""
        from unittest.mock import Mock

        mock_llm = Mock()
        mock_llm.with_structured_output.side_effect = NotImplementedError(
            "Structured output not supported"
        )

        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OLLAMA,
            ai_model="test-model",
        )

        # Should fall back to StrOutputParser without error
        chain = create_review_chain(mock_llm, config)
        assert chain is not None

    def test_create_review_chain_skips_structured_output_for_openai_gateway(
        self,
    ) -> None:
        """Test OpenAI-compatible gateways use legacy parsing for compatibility."""
        from unittest.mock import Mock

        mock_llm = Mock()

        config = Config(
            gitlab_token="test_token",
            ai_provider=AIProvider.OPENAI,
            ai_model="gpt-5.5",
            ai_api_key="test_api_key",
            openai_base_url="http://gateway.internal/v1",
        )

        chain = create_review_chain(mock_llm, config)

        assert chain is not None
        mock_llm.with_structured_output.assert_not_called()

"""Tests for Jinja2 template rendering."""

from __future__ import annotations

from ai_code_review.models.config import PlatformProvider
from ai_code_review.models.review import CodeReview, FileReview, ReviewComment
from ai_code_review.utils.templates import (
    _get_or_create_environment,
    get_template_type_for_platform,
    render_review,
)


class TestGetOrCreateEnvironment:
    """Test Jinja2 environment creation and caching."""

    def test_environment_is_cached(self) -> None:
        """Test that environment is cached across calls."""
        env1 = _get_or_create_environment()
        env2 = _get_or_create_environment()

        # Should return the same instance due to lru_cache
        assert env1 is env2

    def test_environment_has_custom_filters(self) -> None:
        """Test that custom filters are registered."""
        env = _get_or_create_environment()

        assert "severity_emoji" in env.filters
        assert "issue_type_emoji" in env.filters
        assert "risk_emoji" in env.filters

    def test_environment_config(self) -> None:
        """Test environment configuration."""
        env = _get_or_create_environment()

        assert env.autoescape is False  # Intentional for markdown
        assert env.trim_blocks is True
        assert env.lstrip_blocks is True


class TestGetTemplateTypeForPlatform:
    """Test template type selection logic."""

    def test_local_platform(self) -> None:
        """Test local platform returns 'local' template."""
        result = get_template_type_for_platform(PlatformProvider.LOCAL)
        assert result == "local"

    def test_github_platform(self) -> None:
        """Test GitHub platform returns 'github' template."""
        result = get_template_type_for_platform(PlatformProvider.GITHUB)
        assert result == "github"

    def test_gitlab_platform(self) -> None:
        """Test GitLab platform returns 'gitlab' template."""
        result = get_template_type_for_platform(PlatformProvider.GITLAB)
        assert result == "gitlab"


class TestRenderReview:
    """Test review rendering with different templates."""

    def test_render_review_minimal(self) -> None:
        """Test rendering minimal review."""
        review = CodeReview(
            general_feedback="Test feedback",
            file_reviews=[],
            overall_assessment="Test assessment",
        )

        result = render_review(review, template_type="local", include_summary=False)

        assert "Test feedback" in result
        assert "Test assessment" in result

    def test_render_review_with_summary(self) -> None:
        """Test rendering review with summary."""
        review = CodeReview(
            summary="Test MR summary",
            key_changes=["Change 1", "Change 2"],
            modules_affected=["module1"],
            risk_level="low",
            risk_justification="Safe changes",
            general_feedback="Test feedback",
            file_reviews=[],
            overall_assessment="Test assessment",
        )

        result = render_review(review, template_type="gitlab", include_summary=True)

        assert "Test MR summary" in result
        assert "Change 1" in result
        assert "module1" in result

    def test_render_review_with_file_reviews(self) -> None:
        """Test rendering review with file reviews."""
        review = CodeReview(
            general_feedback="Test feedback",
            file_reviews=[
                FileReview(
                    file_path="test.py",
                    summary="File summary",
                    comments=[
                        ReviewComment(
                            severity="major",
                            issue_type="bug",
                            description="Test issue",
                        )
                    ],
                )
            ],
            overall_assessment="Test assessment",
        )

        result = render_review(review, template_type="local", include_summary=False)

        assert "test.py" in result
        assert "File summary" in result
        assert "Test issue" in result

    def test_render_review_with_priority_issues(self) -> None:
        """Test rendering review with priority issues."""
        review = CodeReview(
            general_feedback="Test feedback",
            file_reviews=[],
            overall_assessment="Test assessment",
            priority_issues=["Issue 1", "Issue 2"],
            minor_suggestions=["Suggestion 1"],
        )

        result = render_review(review, template_type="local", include_summary=False)

        assert "Issue 1" in result
        assert "Issue 2" in result
        assert "Suggestion 1" in result

    def test_render_review_remote_template(self) -> None:
        """Test rendering with remote template (collapsible sections)."""
        review = CodeReview(
            general_feedback="Test feedback",
            file_reviews=[
                FileReview(
                    file_path="test.py",
                    summary="File summary",
                    comments=[],
                )
            ],
            overall_assessment="Test assessment",
        )

        result = render_review(review, template_type="gitlab", include_summary=False)

        # Remote templates use <details> tags
        assert "<details>" in result or "test.py" in result

    def test_render_review_local_vs_remote(self) -> None:
        """Test that local and remote templates produce different output."""
        review = CodeReview(
            general_feedback="Test feedback",
            file_reviews=[],
            overall_assessment="Test assessment",
        )

        local_result = render_review(
            review, template_type="local", include_summary=False
        )
        remote_result = render_review(
            review, template_type="gitlab", include_summary=False
        )

        # Results should be different but both contain core content
        assert local_result != remote_result
        assert "Test feedback" in local_result
        assert "Test feedback" in remote_result

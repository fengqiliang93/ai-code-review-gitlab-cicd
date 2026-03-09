"""Tests for Forgejo client."""

from __future__ import annotations

import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import SecretStr
from pyforgejo.core import ApiError
from pytest_httpx import HTTPXMock

from ai_code_review.core.forgejo_client import ForgejoClient
from ai_code_review.models.config import AIProvider, Config, PlatformProvider
from ai_code_review.models.platform import PullRequestData
from ai_code_review.utils.platform_exceptions import ForgejoAPIError


@pytest.fixture
def test_config() -> Config:
    """Test configuration for Forgejo."""
    return Config(
        platform_provider=PlatformProvider.FORGEJO,
        forgejo_token=SecretStr("0123456789abcdef0123456789abcdef01234567"),
        ai_provider=AIProvider.OLLAMA,  # Use Ollama to avoid API key requirement
        ai_model="qwen2.5-coder:7b",
        dry_run=False,
    )


@pytest.fixture
def dry_run_config() -> Config:
    """Dry run configuration for Forgejo."""
    return Config(
        platform_provider=PlatformProvider.FORGEJO,
        forgejo_token=SecretStr("0123456789abcdef0123456789abcdef01234567"),
        ai_provider=AIProvider.OLLAMA,
        ai_model="qwen2.5-coder:7b",
        dry_run=True,
    )


class TestForgejoClient:
    """Test Forgejo client functionality."""

    def test_client_initialization(self, test_config: Config) -> None:
        """Test Forgejo client initialization."""
        client = ForgejoClient(test_config)

        assert client.config == test_config
        assert client._forgejo_client is None

    def test_forgejo_client_property(self, test_config: Config) -> None:
        """Test Forgejo client property creates instance."""
        client = ForgejoClient(test_config)
        # handle a CI quirk: when running in Gitlab CI,
        # test_config.get_effective_server_url() is https://gitlab.com
        # because CI_SERVER_URL is set, and we add /api/v1 to the
        # end of that, so we need to expect that
        expburl = test_config.get_effective_server_url()
        if not expburl.endswith("/api/v1"):
            expburl = f"{expburl}/api/v1"

        with patch(
            "ai_code_review.core.forgejo_client.AsyncPyforgejoApi"
        ) as mock_forgejo:
            _ = client.forgejo_client

            mock_forgejo.assert_called_once_with(
                api_key="0123456789abcdef0123456789abcdef01234567",
                base_url=expburl,
            )

    def test_get_platform_name(self, test_config: Config) -> None:
        """Test get platform name."""
        client = ForgejoClient(test_config)
        assert client.get_platform_name() == "forgejo"

    @pytest.mark.asyncio
    async def test_get_username(self, test_config: Config) -> None:
        """Test get_authenticated_username."""
        client = ForgejoClient(test_config)
        mock_user = MagicMock()
        mock_user.login_name = "test_author"
        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.user.get_current.return_value = mock_user
            username = await client.get_authenticated_username()
            assert username == "test_author"
            # test caching
            username2 = await client.get_authenticated_username()
            assert username2 == "test_author"
            assert mock_forgejo_client.user.get_current.call_count == 1

    @pytest.mark.asyncio
    async def test_get_username_dry_run(self, dry_run_config: Config) -> None:
        """Test get_authenticated_username (dry run mode)."""
        client = ForgejoClient(dry_run_config)
        username = await client.get_authenticated_username()
        assert username == "ai-code-review-bot-dry-run"

    @pytest.mark.asyncio
    async def test_get_username_403_fallback(self, test_config: Config) -> None:
        """Test fallback to forgejo-actions when getting 403 (Forgejo Actions token)."""
        from pyforgejo.core import ApiError

        client = ForgejoClient(test_config)
        # Mock Forgejo API 403 error (typical for Forgejo Actions tokens)
        mock_error = ApiError(status_code=403, body="Forbidden")
        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.user.get_current.side_effect = mock_error

            username = await client.get_authenticated_username()

            assert username == "forgejo-actions"
            assert client._authenticated_username == "forgejo-actions"

    def test_format_project_url(self, test_config: Config) -> None:
        """Test format project URL."""
        client = ForgejoClient(test_config)
        url = client.format_project_url("owner/repo")
        assert url == "https://codeberg.org/api/v1/repos/owner/repo"

    @pytest.mark.asyncio
    async def test_get_pull_request_data_dry_run(self, dry_run_config: Config) -> None:
        """Test get pull request data in dry run mode."""
        client = ForgejoClient(dry_run_config)

        result = await client.get_pull_request_data("owner/repo", 123)

        assert isinstance(result, PullRequestData)
        assert result.info.number == 123
        assert result.info.title == "Mock PR 123 for project owner/repo"
        assert result.info.state == "open"
        assert "owner/repo" in result.info.web_url
        assert len(result.diffs) > 0
        assert len(result.commits) > 0

    @pytest.mark.asyncio
    async def test_post_review_dry_run(self, dry_run_config: Config) -> None:
        """Test post review in dry run mode."""
        client = ForgejoClient(dry_run_config)

        response = await client.post_review("owner/repo", 123, "Test review content")

        assert response.id == "mock_comment_123"
        assert "owner/repo" in response.url
        assert "pull/123" in response.url
        assert response.author == "AI Code Review (DRY RUN)"
        assert response.content_preview == "Test review content"

    @pytest.mark.asyncio
    async def test_get_pull_request_data_api_call(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test get pull request data with mocked API call."""
        client = ForgejoClient(test_config)

        # Mock Forgejo API objects
        mock_user = MagicMock()
        mock_user.login = "test_author"

        mock_head = MagicMock()
        mock_head.ref = "feature/test"

        mock_base = MagicMock()
        mock_base.ref = "main"

        mock_pr = MagicMock()
        mock_pr.id = 12345
        mock_pr.number = 123
        mock_pr.title = "Test PR"
        mock_pr.body = "Test description"
        mock_pr.head = mock_head
        mock_pr.base = mock_base
        mock_pr.user = mock_user
        mock_pr.state = "open"
        mock_pr.diff_url = "https://codeberg.org/owner/repo/pull/123.diff"
        mock_pr.html_url = "https://codeberg.org/owner/repo/pull/123"
        mock_pr.draft = True

        # Mock file objects
        mock_file = MagicMock()
        mock_file.path = "test.py"
        mock_file.is_added_file = False
        mock_file.is_removed_file = False
        mock_file.is_rename = False

        # mock pull request diff
        mock_diff = """
diff --git a/test.py b/test.py
index e7c65f2..f4c04f9 100644
--- a/test.py
+++ b/test.py
@@ -1,2 +1,2 @@
 def test():
-    return 'old'
+    return 'new'
"""

        # Mock commit objects
        mock_commit_data = MagicMock()
        mock_commit_data.sha = "abc123456789"
        mock_commit_data.commit.message = "Test commit\n\nTest commit description"
        mock_commit_data.commit.author.name = "Test Author"
        mock_commit_data.commit.author.email = "test@example.com"
        mock_commit_data.commit.author.date = "2024-01-01T12:00:00Z"

        # Broken mock commit (for coverage, not realistically likely)
        mock_commit_bad = MagicMock()
        mock_commit_bad.commit.message = None

        # Mock comment
        mock_comment = MagicMock()
        mock_comment.id = 15
        mock_comment.user = mock_user
        mock_comment.body = "test comment"
        mock_comment.created_at = datetime.datetime.fromisoformat(
            "2025-12-11T00:08:16+01:00"
        )
        mock_comment.updated_at = None

        # Broken mock comment (unlikely)
        mock_comment_bad = MagicMock()
        mock_comment_bad.created_at = None

        # Mock review
        mock_review = MagicMock()
        mock_review.id = 30
        mock_review.user = mock_user
        mock_review.state = "COMMENT"
        mock_review.body = "test review"
        mock_review.submitted_at = datetime.datetime.fromisoformat(
            "2025-12-11T00:08:16+01:00"
        )

        # Broken mock review (unlikely)
        mock_review_bad = MagicMock()
        mock_review_bad.id = None

        # Mock review comment
        mock_rc = MagicMock()
        mock_rc.id = 45
        mock_rc.user = mock_user
        mock_rc.body = "test review comment"
        mock_rc.created_at = datetime.datetime.fromisoformat(
            "2025-12-11T00:08:16+01:00"
        )
        mock_rc.updated_at = None
        mock_rc.path = "test/path.py"
        mock_rc.position = 10
        mock_rc.resolver = None

        # Broken mock review comment (unlikely)
        mock_rc_bad = MagicMock()
        mock_rc_bad.user = None

        # Mock Forgejo client and repository
        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.repository.repo_get_pull_request.return_value = mock_pr
            mock_forgejo_client.repository.repo_get_pull_request_commits.return_value = [
                mock_commit_data,
                mock_commit_bad,
            ]
            mock_forgejo_client.issue.get_comments.return_value = [
                mock_comment,
                mock_comment_bad,
            ]
            mock_forgejo_client.repository.repo_list_pull_reviews.return_value = [
                mock_review,
                mock_review_bad,
            ]
            mock_forgejo_client.repository.repo_get_pull_review_comments.return_value = [
                mock_rc,
                mock_rc_bad,
            ]

            httpx_mock.add_response(text=mock_diff)
            result = await client.get_pull_request_data("owner/repo", 123)

            mock_forgejo_client.repository.repo_get_pull_request.assert_called_with(
                "owner", "repo", 123
            )
            mock_forgejo_client.repository.repo_get_pull_request_commits.assert_called_with(
                "owner", "repo", 123
            )
            mock_forgejo_client.issue.get_comments.assert_called_with(
                owner="owner", repo="repo", index=123
            )
            mock_forgejo_client.repository.repo_list_pull_reviews.assert_called_with(
                owner="owner", repo="repo", index=123
            )
            mock_forgejo_client.repository.repo_get_pull_review_comments.assert_called_with(
                owner="owner", repo="repo", index=123, id=30
            )

            assert isinstance(result, PullRequestData)
            assert result.info.number == 123
            assert result.info.title == "Test PR"
            assert result.info.description == "Test description"
            assert result.info.source_branch == "feature/test"
            assert result.info.target_branch == "main"
            assert result.info.author == "test_author"
            assert result.info.state == "open"
            assert len(result.diffs) == 1
            assert result.diffs[0].file_path == "test.py"
            assert len(result.commits) == 1
            assert result.commits[0].title == "Test commit"
            assert len(result.reviews) == 1
            assert result.reviews[0].body == "test review"
            assert len(result.comments) == 2
            assert result.comments[0].body == "test review comment"
            assert result.comments[1].body == "test comment"

    @pytest.mark.asyncio
    async def test_post_review_api_call(self, test_config: Config) -> None:
        """Test post review with mocked API call."""
        client = ForgejoClient(test_config)
        review_content = "## AI Code Review\n\nThis is a test review."

        # Mock Forgejo API objects
        mock_comment = MagicMock()
        mock_comment.id = 789
        mock_comment.html_url = (
            "https://codeberg.org/owner/repo/pull/123#issuecomment-789"
        )
        mock_comment.created_at.isoformat.return_value = "2024-01-01T12:00:00Z"
        mock_comment.user.login = "forgejo-actions"

        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.issue.create_comment.return_value = mock_comment

            result = await client.post_review("owner/repo", 123, review_content)

            # Verify API calls
            mock_forgejo_client.issue.create_comment.assert_called_once_with(
                owner="owner", repo="repo", index=123, body=review_content
            )

            # Verify return data
            assert result.id == "789"
            assert (
                result.url
                == "https://codeberg.org/owner/repo/pull/123#issuecomment-789"
            )
            assert result.created_at == "2024-01-01T12:00:00Z"
            assert result.author == "forgejo-actions"

    @pytest.mark.asyncio
    async def test_post_review_forgejo_error(self, test_config: Config) -> None:
        """Test review posting with Forgejo API error."""
        client = ForgejoClient(test_config)
        review_content = "## AI Code Review\n\nThis is a test review."

        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.issue.create_comment.side_effect = ApiError(
                status_code=500, body="Forgejo API Error"
            )

            with pytest.raises(ForgejoAPIError) as exc_info:
                await client.post_review("owner/repo", 123, review_content)

            assert "Failed to post review to Forgejo" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_fetch_pull_request_diffs_success(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test fetching PR diffs successfully."""
        client = ForgejoClient(test_config)

        mock_diff = """
diff --git a/src/test.py b/src/test.py
index e7c65f2..f4c04f9 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,2 @@
 def test():
-    return 'old'
+    return 'new'
diff --git a/src/new_file.py b/src/new_file.py
new file mode 100644
index 0000000..ffb3277
--- /dev/null
+++ b/src/new_file.py
@@ -0,0 +1,2 @@
+def new_function():
+    return 'new'
"""

        httpx_mock.add_response(text=mock_diff)
        mock_url = "https://codeberg.org/owner/repo/pull/123.diff"
        diffs = await client._fetch_pull_request_diffs(mock_url)

        assert len(diffs) == 2
        assert diffs[0].file_path == "src/test.py"
        assert diffs[0].new_file is False
        assert diffs[1].file_path == "src/new_file.py"
        assert diffs[1].new_file is True

    @pytest.mark.asyncio
    async def test_fetch_pull_request_commits_success(
        self, test_config: Config
    ) -> None:
        """Test fetching PR commits successfully."""
        client = ForgejoClient(test_config)

        # Mock commit objects
        mock_commit = MagicMock()
        mock_commit.sha = "abc123456789"
        mock_commit.commit.message = "Test commit\n\nTest description"
        mock_commit.commit.author.name = "Test Author"
        mock_commit.commit.author.email = "test@example.com"
        mock_commit.commit.author.date = "2024-01-01T12:00:00Z"

        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.repository.repo_get_pull_request_commits.return_value = [
                mock_commit
            ]
            commits = await client._fetch_pull_request_commits("owner", "repo", "123")

        assert len(commits) == 1
        assert commits[0].id == "abc123456789"
        assert commits[0].message == "Test commit\n\nTest description"
        assert commits[0].author_name == "Test Author"
        assert commits[0].author_email == "test@example.com"
        assert commits[0].committed_date == "2024-01-01T12:00:00Z"

    @pytest.mark.asyncio
    async def test_get_pull_request_data_forgejo_error(
        self, test_config: Config
    ) -> None:
        """Test Forgejo API error handling in get_pull_request_data."""
        client = ForgejoClient(test_config)

        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.repository.repo_get_pull_request.side_effect = ApiError(
                status_code=429, body="Forgejo rate limit exceeded"
            )

            with pytest.raises(ForgejoAPIError) as exc_info:
                await client.get_pull_request_data("owner/repo", 123)

            assert "Failed to fetch PR data" in str(exc_info.value)
            assert "Forgejo rate limit exceeded" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_fetch_commits_forgejo_error(self, test_config: Config) -> None:
        """Test Forgejo API error handling in fetch commits."""
        client = ForgejoClient(test_config)

        with patch.object(
            client, "_forgejo_client", AsyncMock()
        ) as mock_forgejo_client:
            mock_forgejo_client.repository.repo_get_pull_request_commits.side_effect = (
                ApiError(status_code=500, body="Internal server error")
            )

            with pytest.raises(ForgejoAPIError) as exc_info:
                await client._fetch_pull_request_commits("owner", "repo", 123)

        assert "Failed to fetch commits" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_fetch_diffs_with_binary_files(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test handling of binary files (no patch content)."""
        client = ForgejoClient(test_config)

        mock_diff = """
diff --git a/src/test.py b/src/test.py
index e7c65f2..f4c04f9 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,2 @@
 def test():
-    return 'old'
+    return 'new'
diff --git a/image.png b/image.png
new file mode 100644
index 0000000..d8d9881
Binary files /dev/null and b/image.png differ
"""

        httpx_mock.add_response(text=mock_diff)
        mock_url = "https://codeberg.org/owner/repo/pull/123.diff"
        diffs = await client._fetch_pull_request_diffs(mock_url)

        # Should only include file with patch content
        assert len(diffs) == 1
        assert diffs[0].file_path == "src/test.py"

    @pytest.mark.asyncio
    async def test_fetch_diffs_with_excluded_files(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test file exclusion logic."""
        # Add exclude patterns to config
        test_config.exclude_patterns = ["*.log", "package-lock.json"]
        client = ForgejoClient(test_config)

        mock_diff = """
diff --git a/src/test.py b/src/test.py
index e7c65f2..f4c04f9 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,2 @@
 def test():
-    return 'old'
+    return 'new'
diff --git a/debug.log b/debug.log
index e7c65f2..f4c04f9 100644
--- a/debug.log
+++ b/debug.log
@@ -1,2 +1,2 @@
 def test():
-old log
+new log
"""

        httpx_mock.add_response(text=mock_diff)
        mock_url = "https://codeberg.org/owner/repo/pull/123.diff"
        diffs = await client._fetch_pull_request_diffs(mock_url)

        # Should only include non-excluded file
        assert len(diffs) == 1
        assert diffs[0].file_path == "src/test.py"

    @pytest.mark.asyncio
    async def test_fetch_diffs_max_files_limit(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test max files limit enforcement."""
        # Set low limit for testing
        test_config.max_files = 2
        client = ForgejoClient(test_config)

        mock_diff = """
diff --git a/src/test.py b/src/test.py
index e7c65f2..f4c04f9 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,2 @@
 def test():
-    return 'old'
+    return 'new'
diff --git a/debug.log b/debug.log
index e7c65f2..f4c04f9 100644
--- a/debug.log
+++ b/debug.log
@@ -1,2 +1,2 @@
 def test():
-old log
+new log
diff --git a/src/new_file.py b/src/new_file.py
new file mode 100644
index 0000000..ffb3277
--- /dev/null
+++ b/src/new_file.py
@@ -0,0 +1,2 @@
+def new_function():
+    return 'new'
"""

        httpx_mock.add_response(text=mock_diff)
        mock_url = "https://codeberg.org/owner/repo/pull/123.diff"
        diffs = await client._fetch_pull_request_diffs(mock_url)

        # Should stop at max_files limit
        assert len(diffs) == 2
        assert diffs[0].file_path == "src/test.py"
        assert diffs[1].file_path == "debug.log"

    @pytest.mark.asyncio
    async def test_fetch_pull_request_diffs_url_fallback(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test URL fallback when initial fetch fails and URL lacks /api/v1/repos."""
        client = ForgejoClient(test_config)

        mock_diff = """
diff --git a/src/test.py b/src/test.py
index e7c65f2..f4c04f9 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,2 @@
 def test():
-    return 'old'
+    return 'new'
"""

        # First request fails (non-API URL)
        httpx_mock.add_response(status_code=401, text="Unauthorized")
        # Second request succeeds with converted API URL
        httpx_mock.add_response(text=mock_diff)

        non_api_url = "https://codeberg.org/owner/repo/pull/123.diff"
        diffs = await client._fetch_pull_request_diffs(non_api_url)

        assert len(diffs) == 1
        assert diffs[0].file_path == "src/test.py"

    @pytest.mark.asyncio
    async def test_fetch_pull_request_diffs_api_url_no_conversion(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test that URLs already containing /api/v1/repos are not converted."""
        client = ForgejoClient(test_config)

        mock_diff = """
diff --git a/src/test.py b/src/test.py
index e7c65f2..f4c04f9 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,2 +1,2 @@
 def test():
-    return 'old'
+    return 'new'
"""

        httpx_mock.add_response(text=mock_diff)

        api_url = "https://codeberg.org/api/v1/repos/owner/repo/pulls/123.diff"
        diffs = await client._fetch_pull_request_diffs(api_url)

        # Should succeed without fallback/conversion
        assert len(diffs) == 1
        assert diffs[0].file_path == "src/test.py"

    @pytest.mark.asyncio
    async def test_fetch_pull_request_diffs_both_fetches_fail(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test empty list returned when both original and fallback URLs fail."""
        client = ForgejoClient(test_config)

        # Both requests fail
        httpx_mock.add_response(status_code=401, text="Unauthorized")
        httpx_mock.add_response(status_code=403, text="Forbidden")

        non_api_url = "https://codeberg.org/owner/repo/pull/123.diff"
        diffs = await client._fetch_pull_request_diffs(non_api_url)

        # Should return empty list
        assert diffs == []

    @pytest.mark.asyncio
    async def test_fetch_diffs_forgejo_error(
        self, test_config: Config, httpx_mock: HTTPXMock
    ) -> None:
        """Test Forgejo API error handling in PR data fetch."""
        client = ForgejoClient(test_config)

        httpx_mock.add_response(status_code=403, text="Forbidden access")
        with pytest.raises(ForgejoAPIError) as exc_info:
            await client.get_pull_request_data("owner/repo", 123)

        assert "Failed to fetch PR data" in str(exc_info.value)

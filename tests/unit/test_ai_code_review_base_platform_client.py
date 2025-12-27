"""Tests for base platform client."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from ai_code_review.core.base_platform_client import BasePlatformClient
from ai_code_review.models.config import AIProvider, Config, PlatformProvider


class DummyPlatformClient(BasePlatformClient):
    """Dummy implementation for testing base class functionality."""

    async def _get_authenticated_username_impl(self) -> str:
        return "test_user"

    async def _get_pull_request_data_impl(self, project_id: str, pr_number: int):
        raise NotImplementedError("Not needed for base class tests")

    async def _post_review_impl(
        self, project_id: str, pr_number: int, review_content: str
    ):
        raise NotImplementedError("Not needed for base class tests")

    def get_platform_name(self) -> str:
        return "test"

    def format_project_url(self, project_id: str) -> str:
        return f"https://test.com/{project_id}"


def _make_mock_file(
    path: str,
    *,
    is_binary: bool = False,
    is_added: bool = False,
    is_renamed: bool = False,
    is_deleted: bool = False,
    diff_content: str = "diff content",
) -> MagicMock:
    """Helper to create mock patched files with less boilerplate."""
    mock = MagicMock()
    mock.path = path
    mock.is_binary_file = is_binary
    mock.is_added_file = is_added
    mock.is_rename = is_renamed
    mock.is_removed_file = is_deleted
    mock.__str__ = MagicMock(return_value=diff_content)
    return mock


@pytest.fixture
def test_config() -> Config:
    """Test configuration for base platform client tests."""
    return Config(
        platform_provider=PlatformProvider.GITLAB,
        gitlab_url="https://gitlab.com",
        gitlab_token="test_token",
        ai_provider=AIProvider.ANTHROPIC,
        ai_api_key="test_key",
        exclude_patterns=["*.lock", "*.min.js"],
        max_files=10,
    )


@pytest.fixture
def client(test_config: Config) -> DummyPlatformClient:
    """Create a DummyPlatformClient for testing."""
    return DummyPlatformClient(test_config)


class TestBasePlatformClientConvertPatchset:
    """Test _convert_patchset_to_diffs method."""

    def test_convert_patchset_basic(self, client: DummyPlatformClient) -> None:
        """Test basic patchset conversion."""
        patch_set = [
            _make_mock_file("file1.py", is_added=True, diff_content="diff 1"),
            _make_mock_file("file2.py", diff_content="diff 2"),
        ]

        diffs = client._convert_patchset_to_diffs(patch_set)

        assert len(diffs) == 2
        assert diffs[0].file_path == "file1.py"
        assert diffs[0].new_file is True
        assert diffs[0].diff == "diff 1"
        assert diffs[1].file_path == "file2.py"
        assert diffs[1].diff == "diff 2"

    def test_convert_patchset_filters_binary(self, client: DummyPlatformClient) -> None:
        """Test that binary files are filtered out."""
        patch_set = [
            _make_mock_file("image.png", is_binary=True),
            _make_mock_file("file.py"),
        ]

        diffs = client._convert_patchset_to_diffs(patch_set)

        assert len(diffs) == 1
        assert diffs[0].file_path == "file.py"

    def test_convert_patchset_filters_excluded_patterns(
        self, client: DummyPlatformClient
    ) -> None:
        """Test that files matching exclude patterns are filtered out."""
        patch_set = [
            _make_mock_file("yarn.lock"),  # Matches *.lock
            _make_mock_file("app.min.js"),  # Matches *.min.js
            _make_mock_file("app.py"),
        ]

        diffs = client._convert_patchset_to_diffs(patch_set)

        assert len(diffs) == 1
        assert diffs[0].file_path == "app.py"

    def test_convert_patchset_respects_max_files(self, test_config: Config) -> None:
        """Test that max_files limit is respected."""
        test_config.max_files = 2
        client = DummyPlatformClient(test_config)
        patch_set = [_make_mock_file(f"file{i}.py") for i in range(3)]

        diffs = client._convert_patchset_to_diffs(patch_set)

        assert len(diffs) == 2

    def test_convert_patchset_handles_renamed_files(
        self, client: DummyPlatformClient
    ) -> None:
        """Test that renamed files are properly identified."""
        diffs = client._convert_patchset_to_diffs(
            [_make_mock_file("new_name.py", is_renamed=True)]
        )
        assert diffs[0].renamed_file is True

    def test_convert_patchset_handles_deleted_files(
        self, client: DummyPlatformClient
    ) -> None:
        """Test that deleted files are properly identified."""
        diffs = client._convert_patchset_to_diffs(
            [_make_mock_file("deleted.py", is_deleted=True)]
        )
        assert diffs[0].deleted_file is True

    def test_convert_patchset_empty(self, client: DummyPlatformClient) -> None:
        """Test conversion of empty patchset."""
        assert client._convert_patchset_to_diffs([]) == []


class TestBasePlatformClientFetchDiffViaHttp:
    """Test _fetch_diff_via_http method."""

    DIFF_URL = "https://example.com/diff"
    HEADERS = {"Authorization": "token test"}

    @pytest.mark.asyncio
    async def test_fetch_diff_via_http_success(
        self, client: DummyPlatformClient, httpx_mock
    ) -> None:
        """Test successful HTTP diff fetch."""
        httpx_mock.add_response(url=self.DIFF_URL, status_code=200, text="diff")
        mock_patch_set = [_make_mock_file("file.py")]

        with patch("asyncio.to_thread", return_value=mock_patch_set):
            diffs = await client._fetch_diff_via_http(self.DIFF_URL, self.HEADERS)

        assert diffs is not None
        assert len(diffs) == 1
        assert diffs[0].file_path == "file.py"

    @pytest.mark.asyncio
    async def test_fetch_diff_via_http_non_200_returns_none(
        self, client: DummyPlatformClient, httpx_mock
    ) -> None:
        """Test HTTP diff fetch with non-200 status code returns None."""
        httpx_mock.add_response(url=self.DIFF_URL, status_code=404)

        diffs = await client._fetch_diff_via_http(self.DIFF_URL, self.HEADERS)

        assert diffs is None

    @pytest.mark.asyncio
    async def test_fetch_diff_via_http_exception_returns_none(
        self, client: DummyPlatformClient, httpx_mock
    ) -> None:
        """Test HTTP diff fetch with exception returns None."""
        httpx_mock.add_exception(Exception("Network error"))

        diffs = await client._fetch_diff_via_http(self.DIFF_URL, self.HEADERS)

        assert diffs is None

    @pytest.mark.asyncio
    async def test_fetch_diff_via_http_with_ssl_context(
        self, client: DummyPlatformClient, httpx_mock
    ) -> None:
        """Test HTTP diff fetch with custom SSL context."""
        httpx_mock.add_response(url=self.DIFF_URL, status_code=200, text="diff")

        with patch("asyncio.to_thread", return_value=[]):
            diffs = await client._fetch_diff_via_http(
                self.DIFF_URL, self.HEADERS, ssl_context=MagicMock()
            )

        assert diffs is not None
        assert len(httpx_mock.get_requests()) == 1

    @pytest.mark.asyncio
    async def test_fetch_diff_via_http_filters_binary_and_excluded(
        self, client: DummyPlatformClient, httpx_mock
    ) -> None:
        """Test that HTTP diff fetch applies filtering."""
        httpx_mock.add_response(url=self.DIFF_URL, status_code=200, text="diff")
        mock_patch_set = [
            _make_mock_file("image.png", is_binary=True),
            _make_mock_file("package.lock"),  # Excluded by pattern
            _make_mock_file("app.py"),
        ]

        with patch("asyncio.to_thread", return_value=mock_patch_set):
            diffs = await client._fetch_diff_via_http(self.DIFF_URL, self.HEADERS)

        assert len(diffs) == 1
        assert diffs[0].file_path == "app.py"

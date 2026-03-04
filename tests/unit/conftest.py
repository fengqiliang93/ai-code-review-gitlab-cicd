"""Unit test configuration - prevents slow cloud SDK initialization.

When langchain_google_vertexai.model_garden is imported for the first time,
it attempts to discover GCP credentials by contacting the GCP metadata server
(http://metadata.google.internal/). On non-GCP machines this times out after
~3 seconds, making any test that triggers this import appear slow.

Pre-mocking the module in sys.modules prevents unittest.mock.patch from
performing the real import when tests use @patch("langchain_google_vertexai...").
"""

from __future__ import annotations

import sys
from unittest.mock import MagicMock

import pytest

_GCP_SLOW_MODULES = [
    # langchain_google_vertexai contacts the GCP metadata server on import to
    # discover credentials — times out ~3s on non-GCP machines.
    "langchain_google_vertexai",
    "langchain_google_vertexai.model_garden",
    # langchain_google_genai performs a similar initialization routine on first
    # import, adding ~0.5s of overhead in unit tests.
    "langchain_google_genai",
]


@pytest.fixture(autouse=True, scope="session")
def mock_slow_gcp_imports() -> None:
    """Pre-mock langchain_google_vertexai to avoid the GCP metadata server timeout.

    The GCP SDK contacts http://metadata.google.internal/ at import time to
    discover credentials. This call times out (~3s) on any machine that is not
    a GCP VM. By placing a MagicMock in sys.modules before any test runs, the
    real import never happens and unittest.mock.patch can still replace the
    class attribute as expected.

    Only modules not already present in sys.modules are replaced, so tests that
    explicitly import the real SDK (integration tests) are not affected.
    """
    injected: list[str] = []
    for module_name in _GCP_SLOW_MODULES:
        if module_name not in sys.modules:
            sys.modules[module_name] = MagicMock()
            injected.append(module_name)

    yield

    for module_name in injected:
        sys.modules.pop(module_name, None)

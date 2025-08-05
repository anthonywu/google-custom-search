"""
Shared pytest fixtures and configuration for all tests.

The conftest.py file in pytest serves as a local, per-directory
plugin that allows for sharing fixtures, hooks, and configurations
across multiple test files within a specific directory or its subdirectories.
"""

import os
import pytest
import time
import google_custom_search


@pytest.fixture(autouse=True)
def rate_limit_delay():
    """Add delay after each test to avoid rate limiting."""
    yield
    time.sleep(1)  # 1 second delay after each test


@pytest.fixture
def credentials():
    """Get API credentials from environment."""
    engine_id = os.environ.get("GOOGLE_SEARCH_ENGINE_ID")
    api_key = os.environ.get("GOOGLE_SEARCH_API_KEY") or os.environ.get(
        "GOOGLE_API_KEY"
    )

    if not engine_id or not api_key:
        pytest.skip("Missing required environment variables")

    return {"engine_id": engine_id, "api_key": api_key}


@pytest.fixture
def requests_adapter(credentials):
    """Create RequestsAdapter instance."""
    return google_custom_search.RequestsAdapter(
        apikey=credentials["api_key"], engine_id=credentials["engine_id"]
    )


@pytest.fixture
def httpx_adapter(credentials):
    """Create HttpxAdapter instance."""
    return google_custom_search.HttpxAdapter(
        apikey=credentials["api_key"], engine_id=credentials["engine_id"]
    )


@pytest.fixture
def aiohttp_adapter(credentials):
    """Create AiohttpAdapter instance.

    Note: This creates the adapter but doesn't initialize the session.
    The session will be created when entering the async context manager.
    """
    return google_custom_search.AiohttpAdapter(
        apikey=credentials["api_key"], engine_id=credentials["engine_id"]
    )

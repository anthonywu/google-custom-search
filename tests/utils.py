"""
Shared test utilities.
"""

import functools
import asyncio
import time
import pytest
import google_custom_search

try:
    import httpx
except ImportError:
    httpx = None


def handle_rate_limit(func):
    """Decorator to handle rate limiting and quota errors."""
    if asyncio.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                await asyncio.sleep(0.5)  # Small delay to avoid rate limits
                return await func(*args, **kwargs)
            except Exception as e:
                # Log the actual error details
                print(f"\n[API Error in {func.__name__}]")

                # Handle httpx errors if httpx is available
                if httpx and isinstance(e, httpx.HTTPStatusError):
                    print(f"HTTP Status: {e.response.status_code}")
                    print(f"Response URL: {e.response.url}")
                    try:
                        print(
                            f"Response Body: {e.response.text[:500]}..."
                        )  # First 500 chars
                    except Exception as e:
                        print(f"Response Body: Could not decode. Error: {e}")
                    if e.response.status_code == 429:
                        pytest.skip("Rate limited by API (429)")
                elif isinstance(e, google_custom_search.ApiNotEnabled):
                    print(f"ApiNotEnabled Error: {e}")
                    print(f"Error Code: {e.code if hasattr(e, 'code') else 'N/A'}")
                    print(
                        f"Error Message: {e.message if hasattr(e, 'message') else str(e)}"
                    )
                    if "429" in str(e) or "Quota exceeded" in str(e):
                        pytest.skip("Rate limited or quota exceeded")
                else:
                    print(f"Other Error Type: {type(e).__name__}")
                    print(f"Error Details: {str(e)}")
                raise

        return async_wrapper
    else:

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                time.sleep(0.5)  # Small delay to avoid rate limits
                return func(*args, **kwargs)
            except Exception as e:
                # Log the actual error details
                print(f"API Error in {func.__name__}] Error: {e}")

                # Handle httpx errors if httpx is available
                if httpx and isinstance(e, httpx.HTTPStatusError):
                    print(f"HTTP Status: {e.response.status_code}")
                    print(f"Response URL: {e.response.url}")
                    try:
                        print(
                            f"Response Body: {e.response.text[:500]}..."
                        )  # First 500 chars
                    except Exception as e:
                        print(f"Response Body: Could not decode. Error: {e}")
                    if e.response.status_code == 429:
                        pytest.skip("Rate limited by API (429)")
                elif isinstance(e, google_custom_search.ApiNotEnabled):
                    print(f"ApiNotEnabled Error: {e}")
                    print(f"Error Code: {e.code if hasattr(e, 'code') else 'N/A'}")
                    print(
                        f"Error Message: {e.message if hasattr(e, 'message') else str(e)}"
                    )
                    if "429" in str(e) or "Quota exceeded" in str(e):
                        pytest.skip("Rate limited or quota exceeded")
                else:
                    print(f"Other Error Type: {type(e).__name__}")
                    print(f"Error Details: {str(e)}")
                raise

        return sync_wrapper

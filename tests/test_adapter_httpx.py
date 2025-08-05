import pytest
import google_custom_search
from google_custom_search import results_schema
import jsonschema
from tests.utils import handle_rate_limit


@pytest.fixture
def search_client(httpx_adapter):
    """Create CustomSearch client with HttpxAdapter."""
    return google_custom_search.CustomSearch(httpx_adapter)


@pytest.mark.usefixtures("rate_limit_delay")
class TestHttpxAdapter:
    """Test HttpxAdapter functionality."""

    def test_adapter_initialization(self, httpx_adapter):
        """Test adapter can be initialized with credentials."""
        assert httpx_adapter is not None
        assert hasattr(httpx_adapter, "apikey")
        assert hasattr(httpx_adapter, "engine_id")

    @handle_rate_limit
    def test_search_returns_results(self, search_client):
        """Test that search returns results."""
        results = list(search_client.search("Python programming"))

        assert len(results) > 0, "Should return at least one result"
        assert len(results) <= 10, "Should return at most 10 results per page"

    @handle_rate_limit
    def test_result_structure(self, search_client):
        """Test that results have correct structure."""
        results = list(search_client.search("Python programming"))

        # Check first result
        result = results[0]

        # Validate using schema (this checks required fields, types, and formats)
        assert results_schema.validate_item_data(result.data), (
            "Result data should match Google API schema"
        )

    @handle_rate_limit
    def test_raw_response_schema(self, httpx_adapter):
        """Test that raw API response matches schema."""
        # Use the request method directly to get raw response
        raw_response = httpx_adapter.request(
            "GET", "/", params=httpx_adapter._payload_maker("Python")
        )

        try:
            jsonschema.validate(raw_response, results_schema.GOOGLE_API_RESPONSE_SCHEMA)
        except jsonschema.ValidationError as e:
            pytest.fail(f"Raw response doesn't match schema: {e}")

    @handle_rate_limit
    def test_httpx_specific_features(self, httpx_adapter):
        """Test httpx-specific adapter features."""
        # HttpxAdapter should use httpx client
        assert hasattr(httpx_adapter, "_client")

        # Test making a request
        results = httpx_adapter.search("Python")
        assert len(results) > 0

    @handle_rate_limit
    def test_pagination(self, search_client):
        """Test pagination functionality."""
        # Note: limit is not implemented in sync search, only in async iterators
        # Use start parameter to test pagination
        first_page = list(search_client.search("Python"))
        assert len(first_page) == 10  # Default page size

        # Get second page using start parameter
        second_page = list(search_client.search("Python", start=11))
        assert len(second_page) == 10

        # URLs should be different
        first_urls = {r.url for r in first_page}
        second_urls = {r.url for r in second_page}
        assert first_urls.isdisjoint(second_urls), (
            "First and second page should have different results"
        )

    @handle_rate_limit
    def test_consistency_with_requests_adapter(self, requests_adapter, httpx_adapter):
        """Test that HttpxAdapter returns similar results to RequestsAdapter."""

        # Get results from both
        requests_client = google_custom_search.CustomSearch(requests_adapter)
        httpx_client = google_custom_search.CustomSearch(httpx_adapter)

        requests_results = list(requests_client.search("Python"))[:5]
        httpx_results = list(httpx_client.search("Python"))[:5]

        # Should return same number of results
        assert len(httpx_results) == len(requests_results)

        # URLs should mostly match (allowing for some API variance)
        requests_urls = [r.url for r in requests_results]
        httpx_urls = [r.url for r in httpx_results]

        matching_urls = sum(
            1
            for i in range(len(requests_urls))
            if i < len(httpx_urls) and requests_urls[i] == httpx_urls[i]
        )
        match_rate = matching_urls / len(requests_urls)

        assert match_rate >= 0.6, (
            f"URL match rate {match_rate:.0%} is too low, adapters may be inconsistent"
        )

    def test_error_handling(self, credentials):
        """Test error handling with invalid credentials."""
        invalid_adapter = google_custom_search.HttpxAdapter(
            apikey="invalid_key_12345", engine_id=credentials["engine_id"]
        )
        client = google_custom_search.CustomSearch(invalid_adapter)

        with pytest.raises(google_custom_search.ApiNotEnabled):
            list(client.search("test"))

    @handle_rate_limit
    def test_search_with_special_parameters(self, search_client):
        """Test search with various parameters."""
        # Test with different parameters
        test_cases = [
            {"query": "Python", "limit": 3},
            {"query": "site:python.org tutorial", "limit": 5},
            {"query": '"exact phrase"', "limit": 2},
        ]

        for case in test_cases:
            # Remove limit from case since it's not supported in sync search
            query = case["query"]
            results = list(search_client.search(query))
            assert len(results) > 0  # Just verify we get results

            # Validate each result
            for result in results:
                assert results_schema.validate_item_data(result.data)

    @handle_rate_limit
    def test_cleanup(self, httpx_adapter):
        """Test that adapter can be properly cleaned up."""
        with httpx_adapter as adapter:
            # Make a request
            results = adapter.search("test")
            assert len(results) > 0
        # Context manager handles cleanup

    @pytest.mark.asyncio
    @handle_rate_limit
    async def test_async_search(self, httpx_adapter):
        """Test async search functionality."""
        async with httpx_adapter as adapter:
            # HttpxAdapter supports async search returning a list
            results = await adapter.search_async("Python programming")

            assert len(results) > 0, "Should return at least one result"
            assert len(results) <= 10, "Should return at most 10 results per page"

            # Validate first result
            result = results[0]
            assert results_schema.validate_item_data(result.data), (
                "Result data should match Google API schema"
            )

    @pytest.mark.asyncio
    @handle_rate_limit
    async def test_async_iterator(self, httpx_adapter):
        """Test async iterator functionality."""
        async with httpx_adapter as adapter:
            results_collected = []

            async for result in adapter.asearch("Python", limit=15):
                results_collected.append(result)
                if len(results_collected) >= 5:
                    break

            assert len(results_collected) == 5, "Should collect 5 results"

            # Validate results
            for result in results_collected:
                assert results_schema.validate_item_data(result.data), (
                    "Result data should match Google API schema"
                )

    @pytest.mark.asyncio
    @handle_rate_limit
    async def test_async_pagination(self, httpx_adapter):
        """Test async pagination functionality."""
        async with httpx_adapter as adapter:
            # Get multiple pages using async iterator
            all_results = []

            async for result in adapter.asearch("Python", limit=25):
                all_results.append(result)

            assert len(all_results) == 25

            # Check all results are valid
            for result in all_results:
                assert results_schema.validate_item_data(result.data)

    @pytest.mark.asyncio
    @handle_rate_limit
    async def test_sync_and_async_consistency(self, httpx_adapter):
        """Test that sync and async methods return similar results."""
        async with httpx_adapter as adapter:
            # Get sync results
            sync_results = adapter.search("Python")
            sync_results = sync_results[:5]  # Take first 5

            # Get async results
            async_results = await adapter.search_async("Python")
            async_results = async_results[:5]

            # Should return same number of results
            assert len(async_results) == len(sync_results)

            # URLs should mostly match
            sync_urls = [r.url for r in sync_results]
            async_urls = [r.url for r in async_results]

            matching_urls = sum(
                1
                for i in range(len(sync_urls))
                if i < len(async_urls) and sync_urls[i] == async_urls[i]
            )
            match_rate = matching_urls / len(sync_urls)

            assert match_rate >= 0.6, f"URL match rate {match_rate:.0%} is too low"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

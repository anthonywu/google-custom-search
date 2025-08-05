import pytest
import asyncio
import google_custom_search
from google_custom_search import results_schema
from tests.utils import handle_rate_limit


@pytest.mark.asyncio
class TestAiohttpAdapter:
    """Test AiohttpAdapter functionality."""

    async def test_adapter_initialization(self, aiohttp_adapter):
        """Test adapter can be initialized with credentials."""
        assert aiohttp_adapter is not None
        assert hasattr(aiohttp_adapter, "apikey")
        assert hasattr(aiohttp_adapter, "engine_id")

    @handle_rate_limit
    async def test_async_search_returns_results(self, aiohttp_adapter):
        """Test that async search returns results."""
        async with aiohttp_adapter as adapter:
            results = await adapter.search("Python programming")

            assert len(results) > 0, "Should return at least one result"
            assert len(results) <= 10, "Should return at most 10 results per page"

    @handle_rate_limit
    async def test_async_iterator(self, aiohttp_adapter):
        """Test async iterator functionality."""
        async with aiohttp_adapter as adapter:
            results_collected = []

            async for result in adapter.asearch("Python", limit=15):
                results_collected.append(result)
                if len(results_collected) >= 5:
                    break

            assert len(results_collected) == 5, "Should collect 5 results"

            # Check structure
            for result in results_collected:
                assert results_schema.validate_item_data(result.data), (
                    "Result data should match Google API schema"
                )

    @handle_rate_limit
    async def test_result_structure(self, aiohttp_adapter):
        """Test that results have correct structure."""
        async with aiohttp_adapter as adapter:
            results = await adapter.search("Python programming")

            # Check first result
            result = results[0]

            # Validate using schema (this checks required fields, types, and formats)
            assert results_schema.validate_item_data(result.data), (
                "Result data should match Google API schema"
            )

    @handle_rate_limit
    async def test_search_async_method(self, aiohttp_adapter):
        """Test search_async method through CustomSearch."""
        async with aiohttp_adapter as adapter:
            search_client = google_custom_search.CustomSearch(adapter)

            results = []
            async for result in search_client.asearch("Python"):
                results.append(result)
                if len(results) >= 5:
                    break

            assert len(results) == 5

            # Validate results
            for result in results:
                assert results_schema.validate_item_data(result.data)

    @handle_rate_limit
    async def test_pagination_with_async(self, aiohttp_adapter):
        """Test async pagination functionality."""
        async with aiohttp_adapter as adapter:
            # Get multiple pages using async iterator
            all_results = []
            page_count = 0

            async for result in adapter.asearch("Python", limit=25):
                all_results.append(result)
                # Track when we move to next page (every 10 results)
                if len(all_results) % 10 == 1 and len(all_results) > 1:
                    page_count += 1

            assert len(all_results) == 25
            assert page_count >= 2, "Should have fetched at least 2 pages"

            # Check all results are valid
            for result in all_results:
                assert results_schema.validate_item_data(result.data)

    @handle_rate_limit
    async def test_consistency_with_requests_adapter(
        self, requests_adapter, aiohttp_adapter
    ):
        """Test that AiohttpAdapter returns similar results to RequestsAdapter."""
        # Use context managers for both adapters
        with requests_adapter:
            requests_client = google_custom_search.CustomSearch(requests_adapter)
            requests_results = list(
                requests_client.search("Python")
            )  # Returns 10 by default
            requests_results = requests_results[:5]  # Take first 5

        async with aiohttp_adapter:
            aiohttp_results = await aiohttp_adapter.search("Python")
            aiohttp_results = aiohttp_results[:5]

            # Should return same number of results
            assert len(aiohttp_results) == len(requests_results)

            # URLs should mostly match
            requests_urls = [r.url for r in requests_results]
            aiohttp_urls = [r.url for r in aiohttp_results]

            matching_urls = sum(
                1
                for i in range(len(requests_urls))
                if i < len(aiohttp_urls) and requests_urls[i] == aiohttp_urls[i]
            )
            match_rate = matching_urls / len(requests_urls)

            assert match_rate >= 0.6, (
                f"URL match rate {match_rate:.0%} is too low, adapters may be inconsistent"
            )

    async def test_error_handling(self, credentials):
        """Test error handling with invalid credentials."""
        invalid_adapter = google_custom_search.AiohttpAdapter(
            apikey="invalid_key_12345", engine_id=credentials["engine_id"]
        )
        async with invalid_adapter as adapter:
            with pytest.raises(google_custom_search.ApiNotEnabled):
                await adapter.search("test")

    @handle_rate_limit
    async def test_concurrent_searches(self, aiohttp_adapter):
        """Test making concurrent searches."""
        async with aiohttp_adapter as adapter:
            # Create multiple search tasks
            queries = ["Python", "JavaScript", "Java", "C++", "Ruby"]
            tasks = [adapter.search(query) for query in queries]

            # Execute concurrently
            results_lists = await asyncio.gather(*tasks)

            # Verify all searches returned results
            assert len(results_lists) == len(queries)
            for i, results in enumerate(results_lists):
                assert len(results) > 0, f"Query '{queries[i]}' should return results"
                # Validate first result
                assert results_schema.validate_item_data(results[0].data)

    @handle_rate_limit
    async def test_async_context_manager(self, aiohttp_adapter):
        """Test using adapter as async context manager if supported."""
        async with aiohttp_adapter as adapter:
            # Test basic usage
            results = await adapter.search("Python")
            assert len(results) > 0

    @handle_rate_limit
    async def test_search_with_special_parameters(self, aiohttp_adapter):
        """Test async search with various parameters."""
        async with aiohttp_adapter as adapter:
            # Test limit parameter in async iterator
            results = []
            async for result in adapter.asearch("Python tutorial", limit=7):
                results.append(result)

            assert len(results) == 7

            # All results should be valid
            for result in results:
                assert results_schema.validate_item_data(result.data)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

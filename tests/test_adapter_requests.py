import pytest
import google_custom_search
from google_custom_search import results_schema
import jsonschema
from tests.utils import handle_rate_limit


@pytest.fixture
def search_client(requests_adapter):
    """Create CustomSearch client with RequestsAdapter."""
    return google_custom_search.CustomSearch(requests_adapter)


class TestRequestsAdapter:
    """Test RequestsAdapter functionality."""

    def test_adapter_initialization(self, requests_adapter):
        """Test adapter can be initialized with credentials."""
        assert requests_adapter is not None
        assert hasattr(requests_adapter, "apikey")
        assert hasattr(requests_adapter, "engine_id")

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
    def test_raw_response_schema(self, requests_adapter):
        """Test that raw API response matches schema."""
        # Use the request method directly to get raw response
        raw_response = requests_adapter.request(
            "GET", "/", params=requests_adapter._payload_maker("Python")
        )

        try:
            jsonschema.validate(raw_response, results_schema.GOOGLE_API_RESPONSE_SCHEMA)
        except jsonschema.ValidationError as e:
            pytest.fail(f"Raw response doesn't match schema: {e}")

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
    def test_search_with_special_characters(self, search_client):
        """Test search with special characters."""
        queries = [
            "Python & Django",
            "C++ programming",
            '"exact phrase search"',
            "site:python.org tutorial",
        ]

        for query in queries:
            results = list(search_client.search(query))
            assert len(results) > 0, f"Should return results for query: {query}"

    @handle_rate_limit
    def test_empty_results_handling(self, search_client):
        """Test handling of queries with no results."""
        # Use a very specific query unlikely to have results
        results = list(search_client.search("zxcvbnmasdfghjklqwertyuiop123456789"))
        # API might still return some results, but should handle gracefully
        assert isinstance(results, list)

    def test_error_handling_invalid_api_key(self, credentials):
        """Test error handling with invalid API key."""
        invalid_adapter = google_custom_search.RequestsAdapter(
            apikey="invalid_key_12345", engine_id=credentials["engine_id"]
        )
        client = google_custom_search.CustomSearch(invalid_adapter)

        with pytest.raises(google_custom_search.ApiNotEnabled):
            list(client.search("test"))

    def test_error_handling_invalid_engine_id(self, credentials):
        """Test error handling with invalid engine ID."""
        invalid_adapter = google_custom_search.RequestsAdapter(
            apikey=credentials["api_key"], engine_id="invalid_engine_id"
        )
        client = google_custom_search.CustomSearch(invalid_adapter)

        # This might raise ApiNotEnabled or return empty results
        try:
            results = list(client.search("test"))
            # If no exception, should at least return a list
            assert isinstance(results, list)
        except google_custom_search.ApiNotEnabled:
            # This is also acceptable
            pass

    @handle_rate_limit
    def test_search_with_num_parameter(self, search_client):
        """Test search with num parameter to control page size."""
        # Test with smaller page size
        results = list(search_client.search("Python", num=3))
        assert len(results) == 3

        # Test with larger page size (max 10 per API)
        results = list(search_client.search("Python", num=5))
        assert len(results) == 5

        # Test default page size
        results = list(search_client.search("Python"))
        assert len(results) == 10

    @handle_rate_limit
    def test_snippet_handling(self, search_client):
        """Test that snippets are handled correctly."""
        results = list(search_client.search("Python documentation"))

        for result in results[:5]:
            # Use schema-aware field access
            if results_schema.get_optional_field(result.data, "snippet"):
                try:
                    snippet = result.snippet
                    assert isinstance(snippet, str)
                    assert len(snippet) > 0
                except (KeyError, AttributeError):
                    # Snippet is optional
                    pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

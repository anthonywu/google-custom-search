"""JSON Schema definitions for Google Custom Search API results."""

import jsonschema
from typing import Dict, Any

# Schema for an individual search result item
SEARCH_RESULT_ITEM_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["title", "url", "display_url"],
    "properties": {
        "title": {
            "type": "string",
            "description": "Plain text title of the search result",
        },
        "url": {
            "type": "string",
            "format": "uri",
            "description": "Full URL of the search result",
        },
        "display_url": {
            "type": "string",
            "description": "Display-friendly URL (typically without protocol)",
        },
        "snippet": {
            "type": ["string", "null"],
            "description": "Text snippet from the search result",
        },
        "html_title": {
            "type": ["string", "null"],
            "description": "HTML-formatted title with <b> tags for query term highlighting",
        },
        "content_hash": {
            "type": "string",
            "pattern": "^[a-f0-9]{32}$",
            "description": "MD5 hash of concatenated title+url+snippet for content stability check",
        },
    },
}

# Schema for Google Custom Search API raw response
GOOGLE_API_RESPONSE_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["items"],
    "properties": {
        "kind": {"type": "string", "const": "customsearch#search"},
        "url": {
            "type": "object",
            "properties": {"type": {"type": "string"}, "template": {"type": "string"}},
        },
        "queries": {
            "type": "object",
            "properties": {
                "request": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "totalResults": {"type": "string"},
                            "searchTerms": {"type": "string"},
                            "count": {"type": "integer"},
                            "startIndex": {"type": "integer"},
                            "inputEncoding": {"type": "string"},
                            "outputEncoding": {"type": "string"},
                            "safe": {"type": "string"},
                            "cx": {"type": "string"},
                        },
                    },
                },
                "nextPage": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "totalResults": {"type": "string"},
                            "searchTerms": {"type": "string"},
                            "count": {"type": "integer"},
                            "startIndex": {"type": "integer"},
                            "inputEncoding": {"type": "string"},
                            "outputEncoding": {"type": "string"},
                            "safe": {"type": "string"},
                            "cx": {"type": "string"},
                        },
                    },
                },
            },
        },
        "context": {"type": "object", "properties": {"title": {"type": "string"}}},
        "searchInformation": {
            "type": "object",
            "properties": {
                "searchTime": {"type": "number"},
                "formattedSearchTime": {"type": "string"},
                "totalResults": {"type": "string"},
                "formattedTotalResults": {"type": "string"},
            },
        },
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["title", "link", "displayLink"],
                "properties": {
                    "kind": {"type": "string", "const": "customsearch#result"},
                    "title": {"type": "string"},
                    "htmlTitle": {"type": "string"},
                    "link": {"type": "string", "format": "uri"},
                    "displayLink": {"type": "string"},
                    "snippet": {"type": "string"},
                    "htmlSnippet": {"type": "string"},
                    "cacheId": {"type": "string"},
                    "formattedUrl": {"type": "string"},
                    "htmlFormattedUrl": {"type": "string"},
                    "pagemap": {"type": "object", "additionalProperties": True},
                },
            },
        },
    },
}


def validate_item_data(item_data: Dict[str, Any]) -> bool:
    """
    Validate that item data conforms to Google API item schema.

    Args:
        item_data: Raw data dictionary from Google API

    Returns:
        bool: True if valid, False otherwise
    """
    try:
        item_schema = GOOGLE_API_RESPONSE_SCHEMA["properties"]["items"]["items"]
        jsonschema.validate(item_data, item_schema)
        return True
    except jsonschema.ValidationError:
        return False


def extract_normalized_item(item_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract normalized item data with schema-aware field access.

    Args:
        item_data: Raw data dictionary from Google API

    Returns:
        Dict with normalized fields for our schema
    """
    # After validation, we know required fields exist
    return {
        "title": item_data.get("title", ""),
        "url": item_data.get("link", ""),
        "display_url": item_data.get("displayLink", ""),
        "snippet": item_data.get("snippet"),  # Optional
        "html_title": item_data.get("htmlTitle"),  # Optional
    }


def get_optional_field(
    item_data: Dict[str, Any], field: str, default: Any = None
) -> Any:
    """
    Get optional field from item data with schema awareness.

    Args:
        item_data: Raw data dictionary
        field: Field name to extract
        default: Default value if field is missing

    Returns:
        Field value or default
    """
    # Map property names to raw data keys
    field_mapping = {
        "snippet": "snippet",
        "html_title": "htmlTitle",
        "kind": "kind",
        "cache_id": "cacheId",
        "formatted_url": "formattedUrl",
    }

    raw_field = field_mapping.get(field, field)
    return item_data.get(raw_field, default)

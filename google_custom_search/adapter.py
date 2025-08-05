# google-custom-search - adapter
import os
from typing import Any, List

from abc import ABCMeta, abstractmethod

from requests import Session

try:
    from aiohttp import ClientSession

    aiohttp_mode = True
except ImportError:
    aiohttp_mode = False

try:
    import httpx

    httpx_mode = True
except ImportError:
    httpx_mode = False

from .errors import AsyncError, ApiNotEnabled
from .types import Item

from typing import AsyncGenerator


class BaseAdapter(metaclass=ABCMeta):
    """This is the base class for adapters.

    Args:
        apikey (str): Insert google custom search api key.
        engine_id (str): Insert google custom search engine id.

    Attributes:
        APIURL (str): Google Custom Search API URL
    """

    APIURL = "https://www.googleapis.com/customsearch/v1"
    session: Any = None

    def __init__(
        self, apikey: str | None = None, engine_id: str | None = None, **kwargs
    ):
        self.apikey = apikey or os.environ.get("GOOGLE_SEARCH_API_KEY")
        self.engine_id = engine_id or os.environ["GOOGLE_SEARCH_ENGINE_ID"]

    @abstractmethod
    def request(self, method: str, path: str, *args, **kwargs) -> Any: ...

    @abstractmethod
    def search(self, *args, **kwargs) -> List[Item]: ...

    async def asearch(self, *_args, **_kwargs) -> AsyncGenerator[Item, None]:
        raise NotImplementedError(
            "You can only use 'asearch' on an asynchronous adapter"
        )

    def _from_dict(self, data: dict) -> List[Item]:
        if data.get("error"):
            # Include the full error response for debugging
            error_msg = f"{data['error']['message']}"
            if "details" in data["error"]:
                error_msg += f"\nDetails: {data['error']['details']}"
            raise ApiNotEnabled(data["error"]["code"], error_msg)
        else:
            return [Item(i) for i in data["items"]]

    def _payload_maker(
        self, query: str, *, safe: bool = False, filter_: bool = False, **kwargs
    ) -> dict:
        payload = kwargs | {"key": self.apikey, "cx": self.engine_id, "q": query}
        if safe:
            payload["safe"] = "active"
        if not filter_:
            payload["filter"] = 0
        return payload


class RequestsAdapter(BaseAdapter):
    "This class is requestsadapter for sync mode."

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.__session = Session()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.__session.close()
        return False

    def request(self, method: str, path: str, *args, **kwargs) -> dict:
        return self.__session.request(
            method, self.APIURL + path, *args, **kwargs
        ).json()

    def search(self, *args, **kwargs) -> List[Item]:
        return self._from_dict(
            self.request("GET", "/", params=self._payload_maker(*args, **kwargs))
        )


class AiohttpAdapter(BaseAdapter):
    "This class is aiohttpadapter for async mode."

    def __init__(
        self, apikey: str | None = None, engine_id: str | None = None, **kwargs
    ):
        super().__init__(apikey=apikey, engine_id=engine_id)
        if not aiohttp_mode:
            raise AsyncError("This adapter use aiohttp, so please install aiohttp")
        self.__session = None
        self.__session_args = ()
        self.__session_kwargs = kwargs

    async def _ensure_session(self):
        """Ensure session is created in async context."""
        if self.__session is None:
            self.__session = ClientSession(
                *self.__session_args, **self.__session_kwargs
            )

    async def __aenter__(self):
        await self._ensure_session()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.__session:
            await self.__session.close()
            self.__session = None
        return False

    async def request(self, method: str, path: str, *args, **kwargs) -> dict:
        await self._ensure_session()
        async with self.__session.request(
            method, self.APIURL + path, *args, **kwargs
        ) as r:
            return await r.json()

    async def search(self, *args, **kwargs) -> List[Item]:
        r = await self.request("GET", "/", params=self._payload_maker(*args, **kwargs))
        return self._from_dict(r)

    async def asearch(self, *args, **kwargs) -> AsyncGenerator[Item, None]:
        limit = kwargs.pop("limit", 100)
        yielded = 0

        while True:
            page = await self.search(*args, **kwargs)

            if not page:  # No more results available
                return

            for result in page:
                yield result
                yielded += 1
                if yielded >= limit:
                    return

            if kwargs.get("num", 10) <= 0:
                return

            kwargs["start"] = kwargs.get("start", 1) + len(page)


class HttpxAdapter(BaseAdapter):
    """This class is httpx adapter for both sync and async mode.

    Works with any async framework (asyncio, trio, curio) via anyio.
    """

    def __init__(
        self, apikey: str | None = None, engine_id: str | None = None, *args, **kwargs
    ):
        super().__init__(apikey, engine_id)
        if not httpx_mode:
            raise AsyncError(
                "This adapter uses httpx, please install: pip install google-custom-search[httpx]"
            )
        self._client = httpx.Client(*args, **kwargs)
        self._async_client = None

    def request(self, method: str, path: str, *args, **kwargs) -> dict:
        """Sync request using httpx."""
        try:
            response = self._client.request(method, self.APIURL + path, *args, **kwargs)
            response.raise_for_status()
            data = response.json()
            # Check for API error in response
            if data.get("error"):
                raise ApiNotEnabled(data["error"]["code"], data["error"]["message"])
            return data
        except httpx.HTTPStatusError as e:
            # Convert HTTP errors to ApiNotEnabled for consistency
            if e.response.status_code in (400, 403, 429):
                raise ApiNotEnabled(e.response.status_code, str(e))
            raise

    def search(self, *args, **kwargs) -> List[Item]:
        """Sync search."""
        return self._from_dict(
            self.request("GET", "/", params=self._payload_maker(*args, **kwargs))
        )

    async def _ensure_async_client(self):
        """Ensure async client is initialized."""
        if self._async_client is None:
            self._async_client = httpx.AsyncClient()

    async def arequest(self, method: str, path: str, *args, **kwargs) -> dict:
        """Async request using httpx."""
        await self._ensure_async_client()
        try:
            response = await self._async_client.request(
                method, self.APIURL + path, *args, **kwargs
            )
            response.raise_for_status()
            data = response.json()
            # Check for API error in response
            if data.get("error"):
                raise ApiNotEnabled(data["error"]["code"], data["error"]["message"])
            return data
        except httpx.HTTPStatusError as e:
            # Convert HTTP errors to ApiNotEnabled for consistency
            if e.response.status_code in (400, 403, 429):
                raise ApiNotEnabled(e.response.status_code, str(e))
            raise

    async def asearch(self, *args, **kwargs) -> AsyncGenerator[Item, None]:
        """Async search with iterator support."""
        limit = kwargs.get("limit", 100)
        yielded = 0

        if "limit" in kwargs:
            del kwargs["limit"]

        while True:
            # Get page of results
            results = await self._asearch_page(*args, **kwargs)

            for result in results:
                if yielded >= limit:
                    return
                yield result
                yielded += 1

            # Update pagination
            kwargs["start"] = kwargs.get("start", 1) + kwargs.get("num", 10)

            if kwargs["start"] + kwargs.get("num", 10) > limit:
                kwargs["num"] = limit - kwargs["start"] + 1

            if kwargs.get("num", 10) <= 0:
                return

    async def _asearch_page(self, *args, **kwargs) -> List[Item]:
        """Get a single page of async search results."""
        result = await self.arequest(
            "GET", "/", params=self._payload_maker(*args, **kwargs)
        )
        return self._from_dict(result)

    async def search_async(self, *args, **kwargs) -> List[Item]:
        """Async search returning list (non-iterator)."""
        return await self._asearch_page(*args, **kwargs)

    def close(self):
        """Close the sync client."""
        if hasattr(self, "_client") and self._client:
            self._client.close()

    async def aclose(self):
        """Close the async client."""
        if self._async_client:
            await self._async_client.aclose()
            self._async_client = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.aclose()
        return False

    def __del__(self):
        """Cleanup on deletion."""
        self.close()

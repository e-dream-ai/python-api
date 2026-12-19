import time
import requests
from typing import Optional, Any, Dict
from enum import Enum
from ..types.api_types import ApiResponse

EDREAM_USER_AGENT = "EdreamSDK"

# Seconds to wait for a connection, and for the server to send anything.
# Heroku gives up on a request after 30 seconds, so a longer wait means the reply is lost.
REQUEST_TIMEOUT = (10, 60)
MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 2
# The backend is restarting or overloaded
RETRY_STATUS_CODES = (502, 503, 504)


class ApiClient:
    """
    A client for making HTTP requests to a backend API
    """

    def __init__(self, backend_url: str, api_key: str):
        if backend_url is None or api_key is None:
            raise ValueError(
                "backend_url and api_key must be provided for the first initialization"
            )
        self.backend_url = backend_url
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "*/*",
                "Connection": "keep-alive",
                "Content-Type": "application/json",
                "Authorization": f"Api-Key {self.api_key}",
                "User-Agent": EDREAM_USER_AGENT,
            }
        )

    def _serialize_enums(self, obj: Any) -> Any:
        """
        Recursively convert Enum objects to their values for JSON serialization
        """
        if isinstance(obj, Enum):
            return obj.value
        elif isinstance(obj, dict):
            return {k: self._serialize_enums(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._serialize_enums(item) for item in obj]
        return obj

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        keep_none: bool = False,
        can_repeat: bool = False,
    ) -> ApiResponse:
        """
        Sends a request. By default, top-level None values in data are dropped
        so optional fields can be left as None. With keep_none=True they are
        sent as JSON null, which update endpoints read as "clear this field".

        With can_repeat=True the request is sent again if the reply is lost or the
        backend is unavailable. Use it only where sending the request twice does the
        same as sending it once: the backend may have handled the first one.
        """
        try:
            url = f"{self.backend_url}{endpoint}"
            filtered_data = {
                k: v for k, v in (data or {}).items() if keep_none or v is not None
            }
            serialized_data = self._serialize_enums(filtered_data)
            response = self._send(
                method, url, params, serialized_data, MAX_ATTEMPTS if can_repeat else 1
            )
            response.raise_for_status()
            return ApiResponse(response.json())

        except requests.exceptions.HTTPError as http_err:
            # Handle HTTP errors (e.g., 4xx, 5xx status codes)
            error_message = f"HTTP error occurred: {http_err}"
            error_response = (
                response.json() if response.content else "No response content"
            )
            print(error_message)
            print(f"Error details: {error_response}")
            raise

        except requests.exceptions.RequestException as req_err:
            # Handle other types of request exceptions
            print(f"Request error occurred: {req_err}")
            raise

        except ValueError as val_err:
            # Handle issues with decoding JSON
            print(f"Value error occurred: {val_err}")
            raise

    def _send(
        self,
        method: str,
        url: str,
        params: Optional[Dict[str, Any]],
        data: Dict[str, Any],
        max_attempts: int,
    ) -> requests.Response:
        for attempt in range(1, max_attempts + 1):
            is_last_attempt = attempt == max_attempts
            try:
                response = self.session.request(
                    method, url, params=params, json=data, timeout=REQUEST_TIMEOUT
                )
                if is_last_attempt or response.status_code not in RETRY_STATUS_CODES:
                    return response
                reason = f"status {response.status_code}"
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as err:
                if is_last_attempt:
                    raise
                reason = str(err)
            print(f"Retrying {method} {url} after attempt {attempt}: {reason}")
            time.sleep(RETRY_DELAY_SECONDS * attempt)
        raise ValueError("max_attempts must be at least 1")

    def get(
        self, endpoint: str, params: Optional[Dict[str, Any]] = None
    ) -> ApiResponse:
        return ApiResponse(self._request("GET", endpoint, params=params, can_repeat=True))

    def post(
        self,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None,
        can_repeat: bool = False,
    ) -> ApiResponse:
        return self._request("POST", endpoint, data=data, can_repeat=can_repeat)

    def put(
        self,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None,
        keep_none: bool = False,
    ) -> ApiResponse:
        return self._request("PUT", endpoint, data=data, keep_none=keep_none)

    def delete(
        self, endpoint: str, data: Optional[Dict[str, Any]] = None
    ) -> ApiResponse:
        return self._request("DELETE", endpoint, data=data)


class FeedClient:
    def __init__(self, api_client):
        self.api_client = api_client

    def get_ranked_feed(self, take: int = 10, skip: int = 0):
        params = {"take": take, "skip": skip}
        response = self.api_client.get("/feed/ranked", params=params)
        return response["data"]

    def get_feed(self, take: int = 48, skip: int = 0, search: str = None, 
                 user_uuid: str = None, feed_type: str = None, only_hidden: bool = None):
        """
        Get regular feed content
        
        Args:
            take (int): Number of items to take (default: 48)
            skip (int): Number of items to skip (default: 0)
            search (str, optional): Search query
            user_uuid (str, optional): Filter by user UUID
            feed_type (str, optional): Type filter ("dream", "playlist", "all")
            only_hidden (bool, optional): Show only hidden items
            
        Returns:
            dict: Feed response with feed items and count
        """
        params = {"take": take, "skip": skip}
        if search:
            params["search"] = search
        if user_uuid:
            params["userUUID"] = user_uuid
        if feed_type:
            params["type"] = feed_type
        if only_hidden is not None:
            params["onlyHidden"] = str(only_hidden).lower()
            
        response = self.api_client.get("/feed", params=params)
        return response["data"]

    def get_grouped_feed(self, take: int = 48, skip: int = 0, search: str = None, 
                        user_uuid: str = None, feed_type: str = None, only_hidden: bool = None):
        """
        Get grouped feed content with virtual playlists
        
        Args:
            take (int): Number of items to take (default: 48)
            skip (int): Number of items to skip (default: 0)
            search (str, optional): Search query
            user_uuid (str, optional): Filter by user UUID
            feed_type (str, optional): Type filter ("dream", "playlist", "all")
            only_hidden (bool, optional): Show only hidden items
            
        Returns:
            dict: Grouped feed response with feedItems, virtualPlaylists, and count
        """
        params = {"take": take, "skip": skip}
        if search:
            params["search"] = search
        if user_uuid:
            params["userUUID"] = user_uuid
        if feed_type:
            params["type"] = feed_type
        if only_hidden is not None:
            params["onlyHidden"] = str(only_hidden).lower()
            
        response = self.api_client.get("/feed/grouped", params=params)
        return response["data"]

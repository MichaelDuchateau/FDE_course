"""The agent's connection to the UnderCover backend."""

import httpx

BACKEND_URL = "http://localhost:8000"


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=10)


def refusal(response: httpx.Response) -> str | None:
    """Return the backend's reason if it refused a request."""
    if response.is_client_error:
        return f"Refused: {response.json()['detail']}"
    response.raise_for_status()
    return None

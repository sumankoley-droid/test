"""One place to make outgoing HTTP calls, so tests can swap in httpx.MockTransport."""

import httpx

TIMEOUT = httpx.Timeout(15.0, connect=5.0)

# Tests set this to an httpx.MockTransport. Never call real APIs from tests.
transport: httpx.BaseTransport | None = None


def client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT, transport=transport)


def error_detail(response: httpx.Response) -> str:
    """A short, readable reason from a provider's error response."""
    try:
        body = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error.get("status") or response.status_code)
        message = body.get("message") or body.get("error_description") or error
        if message:
            return str(message)
    return f"HTTP {response.status_code}"

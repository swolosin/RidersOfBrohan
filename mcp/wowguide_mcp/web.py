"""One small JSON-over-HTTP call for the AI backends. Standard library only, so nothing can go missing."""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class Unreachable(OSError):
    """Nothing answered at that address."""


def call(method: str, url: str, body: dict | None = None, headers: dict | None = None, timeout: float = 300) -> tuple[int, str]:
    """-> (HTTP status, response text). HTTP errors are returned, not raised."""
    req = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except TimeoutError:
        raise
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise TimeoutError(str(e.reason)) from None
        raise Unreachable(str(e.reason)) from None

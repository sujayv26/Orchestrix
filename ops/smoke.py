"""Read-only probes for local containers and the approved demo origin."""

import json
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

origin = sys.argv[1].rstrip("/")
url = urlsplit(origin)
if url.scheme != "https" and origin != "http://127.0.0.1:18055":
    raise ValueError("Expected HTTPS or the loopback Compose origin")


def probe(path: str, status: int, mime: str) -> bytes:
    try:
        result = urlopen(Request(origin + path), timeout=30)
    except HTTPError as error:
        result = error
    with result:
        assert result.geturl() == origin + path
        assert result.status == status, (path, result.status)
        assert result.headers.get_content_type() == mime
        assert result.headers.get("X-Correlation-ID")
        if path.endswith("/csrf") and url.scheme == "https":
            cookie = result.headers["Set-Cookie"].lower()
            assert all(v in cookie for v in ("__host-", "secure", "httponly", "samesite=strict"))
        return result.read()


assert json.loads(probe("/health", 200, "application/json"))["status"] == "healthy"
assert json.loads(probe("/ready", 200, "application/json"))["status"] == "ready"
shell = probe("/", 200, "text/html")
assert b'/assets/' in shell and shell == probe("/workspaces/demo/projects/demo", 200, "text/html")
probe("/orchestrix.svg", 200, "image/svg+xml")
probe("/api/v1/auth/me", 401, "application/json")
probe("/api/v1/auth/csrf", 200, "application/json")
probe("/api/v1/absent", 404, "application/json")
probe("/.env", 404, "application/json")
print("Origin smoke passed")

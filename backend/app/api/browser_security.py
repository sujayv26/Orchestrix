"""Browser cookie policy, CSRF validation and bounded local auth throttling."""

from hashlib import sha256
from hmac import compare_digest, digest
from secrets import token_bytes, token_urlsafe
from threading import Lock
from time import monotonic, time
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response

from app.api.errors import APIError
from app.auth import Passwords, token_digest
from app.core.config import Settings
from app.google_oauth import GoogleFlows

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_CSRF_TTL = 1800
_RATE_KEYS = 4096


class AttemptLimiter:
    """Bound fixed-window auth attempts per process, source and normalized identity."""

    def __init__(self, seconds: int) -> None:
        self.seconds = seconds
        self._window = -1
        self._counts: dict[tuple[str, str], int] = {}
        self._lock = Lock()

    def allow(self, keys: tuple[tuple[str, str, int], ...]) -> bool:
        with self._lock:
            window = int(monotonic() // self.seconds)
            if self._window != window:
                self._counts.clear()
                self._window = window
            if len(self._counts) >= _RATE_KEYS or any(
                self._counts.get((scope, value), 0) >= limit for scope, value, limit in keys
            ):
                return False
            for scope, value, _ in keys:
                key = scope, value
                self._counts[key] = self._counts.get(key, 0) + 1
            return True


class BrowserSecurity:
    """Application-scoped browser authentication policy."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.google = GoogleFlows()
        self.passwords = Passwords()
        self.limiter = AttemptLimiter(settings.auth_rate_window_seconds)
        self.secure = not settings.auth_allow_insecure_local_cookies
        prefix = "__Host-" if self.secure else ""
        self.session_cookie = f"{prefix}orchestrix_session"
        self.csrf_cookie = f"{prefix}orchestrix_csrf"
        self.oauth_cookie = f"{prefix}orchestrix_oauth"
        supplied = settings.auth_csrf_secret
        self._key = supplied.get_secret_value().encode() if supplied else token_bytes(32)

    def _sign(self, value: str, session_token: str | None) -> str:
        fingerprint = token_digest(session_token)
        binding = fingerprint.hex() if fingerprint is not None else "preauth"
        return digest(self._key, f"{binding}:{value}".encode(), "sha256").hex()

    def csrf_token(self, session_token: str | None) -> str:
        value = f"{int(time())}.{token_urlsafe(32)}"
        return f"{value}.{self._sign(value, session_token)}"

    def validate_csrf(self, request: Request) -> None:
        if request.headers.get("origin") not in self.settings.auth_trusted_origins:
            raise APIError(403, "CSRF_REJECTED")
        cookie = request.cookies.get(self.csrf_cookie, "")
        header = request.headers.get("x-csrf-token", "")
        if (
            not cookie
            or len(cookie) > 128
            or not cookie.isascii()
            or not header.isascii()
            or not compare_digest(cookie, header)
        ):
            raise APIError(403, "CSRF_REJECTED")
        parts = cookie.split(".")
        if len(parts) != 3 or not parts[0].isdecimal():
            raise APIError(403, "CSRF_REJECTED")
        date, nonce, signature = parts
        if not 0 <= int(time()) - int(date) < _CSRF_TTL or not compare_digest(
            signature, self._sign(f"{date}.{nonce}", request.cookies.get(self.session_cookie))
        ):
            raise APIError(403, "CSRF_REJECTED")

    def set_csrf(self, response: Response, token: str) -> None:
        self._set_cookie(response, self.csrf_cookie, token, _CSRF_TTL)

    def set_session(self, response: Response, token: str) -> None:
        self._set_cookie(response, self.session_cookie, token, self.settings.auth_absolute_seconds)
        self._set_cookie(response, self.csrf_cookie, "", 0)

    def set_oauth_state(self, response: Response, payload: str, max_age: int = 600) -> None:
        signature = digest(self._key, f"oauth:{payload}".encode(), "sha256").hex()
        response.set_cookie(
            self.oauth_cookie,
            f"{payload}.{signature}",
            max_age=max_age,
            path="/",
            secure=self.secure,
            httponly=True,
            samesite="lax",
        )

    def read_oauth_state(self, raw: str | None) -> str | None:
        if not raw or len(raw) > 1024 or not raw.isascii() or "." not in raw:
            return None
        payload, signature = raw.rsplit(".", 1)
        expected = digest(self._key, f"oauth:{payload}".encode(), "sha256").hex()
        return payload if compare_digest(signature, expected) else None

    def clear_oauth_state(self, response: Response) -> None:
        response.set_cookie(
            self.oauth_cookie,
            "",
            max_age=0,
            path="/",
            secure=self.secure,
            httponly=True,
            samesite="lax",
        )

    def clear(self, response: Response) -> None:
        for cookie in (self.session_cookie, self.csrf_cookie):
            self._set_cookie(response, cookie, "", 0)

    def _set_cookie(self, response: Response, name: str, value: str, age: int) -> None:
        response.set_cookie(
            name, value, max_age=age, path="/", secure=self.secure, httponly=True, samesite="strict"
        )

    def throttle_google(self, request: Request, *, subject: str | None = None) -> None:
        keys: tuple[tuple[str, str, int], ...]
        if subject is None:
            source = request.client.host if request.client else "unknown"
            keys = (
                ("all", "", self.settings.auth_global_limit),
                ("login:source", source, self.settings.auth_login_limit),
            )
        else:
            keys = (
                (
                    "google:subject",
                    sha256(subject.encode()).hexdigest(),
                    self.settings.auth_login_limit,
                ),
            )
        if not self.limiter.allow(keys):
            raise HTTPException(429, headers={"Retry-After": str(self.limiter.seconds)})

    def throttle(
        self, request: Request, email: str, *, registration: bool = False, issuance: bool = False
    ) -> None:
        source = request.client.host if request.client is not None else "unknown"
        limit = (
            self.settings.auth_registration_limit
            if registration
            else self.settings.auth_login_limit
        )
        scope = "issue" if issuance else ("register" if registration else "login")
        account = sha256(email.encode()).hexdigest()
        if not self.limiter.allow(
            (
                ("all", "", self.settings.auth_global_limit),
                (f"{scope}:source", source, limit),
                (f"{scope}:account", account, limit),
            )
        ):
            raise HTTPException(429, headers={"Retry-After": str(self.limiter.seconds)})


def browser_security(request: Request) -> BrowserSecurity:
    security: BrowserSecurity = request.app.state.browser_security
    return security


Browser = Annotated[BrowserSecurity, Depends(browser_security)]


def require_browser_csrf(request: Request, security: Browser) -> None:
    if request.method not in _SAFE_METHODS:
        security.validate_csrf(request)

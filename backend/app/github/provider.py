"""Small GitHub REST boundary. Never follow a provider-supplied URL."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from math import ceil
from threading import Lock
from time import monotonic, time
from typing import Annotated, Literal, Protocol

import httpx
from pydantic import AwareDatetime, BaseModel, Field, SecretStr, StringConstraints

from app.core.config import RepositoryGrant

PAGE_SIZE = 25
MAX_PAGES = 2
MAX_BYTES = 2_000_000
Identifier = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
Name = Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"\S")]


class GitHubError(Exception):
    """Only public error codes may leave the provider."""

    def __init__(self, code: str, retry_after: int | None = None):
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


class Label(BaseModel):
    name: Name


class Assignee(BaseModel):
    login: Name


class Issue(BaseModel):
    id: Identifier
    number: Identifier
    title: str = Field(min_length=1, max_length=512)
    body: str | None = Field(max_length=65536)
    state: Literal["open", "closed"]
    labels: list[Label] = Field(max_length=100)
    assignees: list[Assignee] = Field(max_length=20)
    html_url: str
    created_at: AwareDatetime
    updated_at: AwareDatetime


@dataclass(frozen=True)
class Batch:
    issues: list[Issue]
    scanned: int
    next_page: int | None


class IssueProvider(Protocol):
    def verify(self, grant: RepositoryGrant) -> None: ...
    def retrieve(self, grant: RepositoryGrant, page: int) -> Batch: ...
    def changes(self, grant: RepositoryGrant, page: int, since: datetime | None) -> Batch: ...


class GitHub:
    def __init__(
        self, token: SecretStr, timeout: float, transport: httpx.BaseTransport | None = None
    ):
        self._token = token
        self._timeout = timeout
        self._transport = transport
        self._limit_lock = Lock()
        self._blocked_until = 0.0

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url="https://api.github.com",
            headers={
                "Authorization": f"Bearer {self._token.get_secret_value()}",
                "Accept": "application/vnd.github+json",
                "Accept-Encoding": "identity",
                "X-GitHub-Api-Version": "2026-03-10",
                "User-Agent": "Orchestrix",
            },
            timeout=self._timeout,
            follow_redirects=False,
            trust_env=False,
            transport=self._transport,
        )

    def _get(self, client: httpx.Client, path: str) -> object:
        # Only retry a failed connection, never a rate limit, read timeout or denial.
        for attempt in range(2):
            with self._limit_lock:
                remaining = ceil(self._blocked_until - monotonic())
            if remaining > 0:
                raise GitHubError("GITHUB_RATE_LIMITED", remaining)
            try:
                deadline = monotonic() + self._timeout
                with client.stream("GET", path) as response:
                    self._check(response)
                    payload = bytearray()
                    for block in response.iter_bytes():
                        if monotonic() > deadline:
                            raise GitHubError("GITHUB_TIMEOUT")
                        if len(payload) + len(block) > MAX_BYTES:
                            raise GitHubError("GITHUB_INVALID_RESPONSE")
                        payload.extend(block)
                    if self._token.get_secret_value().encode() in payload:
                        raise GitHubError("GITHUB_INVALID_RESPONSE")
                    return json.loads(payload.decode("utf-8"))
            except httpx.TimeoutException:
                raise GitHubError("GITHUB_TIMEOUT") from None
            except httpx.ConnectError:
                if attempt:
                    break
            except httpx.HTTPError:
                break
            except (ValueError, RecursionError):
                raise GitHubError("GITHUB_INVALID_RESPONSE") from None
        raise GitHubError("GITHUB_UNAVAILABLE")

    def _check(self, response: httpx.Response) -> None:
        status = response.status_code
        headers = response.headers
        if status == 429 or (
            status == 403
            and ("retry-after" in headers or headers.get("x-ratelimit-remaining") == "0")
        ):
            retry = headers.get("retry-after", "")
            reset = headers.get("x-ratelimit-reset", "")
            delay = int(retry) if retry.isdecimal() and len(retry) <= 6 else 60
            if (
                headers.get("x-ratelimit-remaining") == "0"
                and reset.isdecimal()
                and len(reset) <= 11
            ):
                delay = max(delay, ceil(int(reset) - time()))
            with self._limit_lock:
                self._blocked_until = max(self._blocked_until, monotonic() + max(delay, 1))
            raise GitHubError("GITHUB_RATE_LIMITED", max(delay, 1))
        if status in (401, 403, 404) or 300 <= status < 400:
            raise GitHubError("GITHUB_ACCESS_DENIED")
        if status != 200:
            raise GitHubError("GITHUB_UNAVAILABLE")
        if headers.get("content-encoding", "identity") != "identity":
            raise GitHubError("GITHUB_INVALID_RESPONSE")

    def _identity(self, client: httpx.Client, grant: RepositoryGrant) -> str:
        path = f"/repos/{grant.repository}"
        data = self._get(client, path)
        if (
            not isinstance(data, dict)
            or type(data.get("id")) is not int
            or data["id"] != grant.repository_id
            or str(data.get("full_name")).lower() != grant.repository.lower()
            or data.get("has_issues") is not True
        ):
            raise GitHubError("GITHUB_ACCESS_DENIED")
        return path + "/issues"

    def verify(self, grant: RepositoryGrant) -> None:
        with self._client() as client:
            path = self._identity(client, grant)
            if not isinstance(self._get(client, path + "?state=all&per_page=1"), list):
                raise GitHubError("GITHUB_INVALID_RESPONSE")

    def retrieve(self, grant: RepositoryGrant, page: int) -> Batch:
        return self._pages(grant, page, "sort=created&direction=desc")

    def changes(self, grant: RepositoryGrant, page: int, since: datetime | None) -> Batch:
        query = "sort=updated&direction=asc"
        if since is not None:
            query += since.astimezone(UTC).strftime("&since=%Y-%m-%dT%H:%M:%SZ")
        return self._pages(grant, page, query)

    def _pages(self, grant: RepositoryGrant, page: int, query: str) -> Batch:
        if not 1 <= page <= 1000:
            raise ValueError("Invalid page")
        issues: list[Issue] = []
        scanned = 0
        with self._client() as client:
            path = self._identity(client, grant)
            for current in range(page, min(page + MAX_PAGES, 1001)):
                rows = self._get(
                    client,
                    f"{path}?state=all&{query}&per_page={PAGE_SIZE}&page={current}",
                )
                if not isinstance(rows, list) or len(rows) > PAGE_SIZE:
                    raise GitHubError("GITHUB_INVALID_RESPONSE")
                scanned += len(rows)
                for row in rows:
                    if isinstance(row, dict) and "pull_request" in row:
                        continue
                    issues.append(self._issue(grant, row))
                if len(rows) == PAGE_SIZE and current == 1000 and query.startswith("sort=updated"):
                    raise GitHubError("GITHUB_PAGE_LIMIT")
                if len(rows) < PAGE_SIZE or current == 1000:
                    return Batch(issues, scanned, None)
        return Batch(issues, scanned, page + MAX_PAGES)

    def _issue(self, grant: RepositoryGrant, row: object) -> Issue:
        try:
            if not isinstance(row, dict) or not all(
                isinstance(row.get(key), str) for key in ("created_at", "updated_at")
            ):
                raise ValueError
            issue = Issue.model_validate(row)
            url = f"https://github.com/{grant.repository}/issues/{issue.number}"
            if (
                issue.html_url.lower() != url.lower()
                or issue.updated_at < issue.created_at
                or not issue.title.strip()
            ):
                raise ValueError
            for value in (
                issue.title,
                issue.body or "",
                *[item.name for item in issue.labels],
                *[a.login for a in issue.assignees],
            ):
                if "\x00" in value or self._token.get_secret_value() in value:
                    raise ValueError
                value.encode("utf-8")
            return issue
        except ValueError:
            raise GitHubError("GITHUB_INVALID_RESPONSE") from None

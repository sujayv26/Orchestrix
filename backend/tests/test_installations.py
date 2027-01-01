"""Installation tokens cannot cross grants or fall back to a PAT."""

from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import InstallationToken, RepositoryGrant, Settings
from app.github.provider import GitHubError
from app.github.service import Installations


def test_grant_binding() -> None:
    scope = {"workspace_id": uuid4(), "project_id": uuid4()}
    grant = RepositoryGrant(
        **scope, repository_id=10, repository="sample/test", user_ids=frozenset({uuid4()})
    )
    key = InstallationToken(
        **scope,
        repository_id=10,
        installation_id=1,
        token=SecretStr("ghs_" + token_urlsafe(30)),
        expires_at=datetime.now(UTC) + timedelta(minutes=20),
    )
    with pytest.raises(ValidationError):
        Settings(github_installations=(key,), github_grants=(grant,))
    settings = Settings(saas_enabled=True, github_installations=(key,), github_grants=(grant,))
    clients = Installations(settings)
    assert key.token.get_secret_value() not in repr(settings)
    assert clients.client(grant)
    with pytest.raises(GitHubError):
        clients.client(grant.model_copy(update={"workspace_id": uuid4()}))

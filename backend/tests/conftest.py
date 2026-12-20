"""Shared pytest switches."""

from pytest import Parser


def pytest_addoption(parser: Parser) -> None:
    parser.addoption(
        "--require-postgres",
        action="store_true",
        help="Fail when credentials for the disposable PostgreSQL integration suite are absent.",
    )

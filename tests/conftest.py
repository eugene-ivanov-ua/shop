import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from sqlalchemy import URL, create_engine, make_url, text

from shop.app import create_app
from tests.driver import Shop
from tests.scripted_provider import ScriptedProvider

MIGRATIONS = Path(__file__).parent.parent / "migrations"


@pytest.fixture(scope="session")
def database_url() -> Iterator[URL]:
    server_url = make_url(os.environ["DATABASE_URL"])
    url = server_url.set(database=f"{server_url.database}_test")
    server = create_engine(server_url, isolation_level="AUTOCOMMIT")

    def drop_database() -> None:
        with server.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))

    drop_database()
    with server.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    database = create_engine(url)
    with database.begin() as connection:
        for migration in sorted(MIGRATIONS.glob("*.sql")):
            connection.exec_driver_sql(migration.read_text())
    database.dispose()

    yield url

    drop_database()
    server.dispose()


@pytest.fixture(scope="session")
def app(database_url: URL) -> Flask:
    return create_app(database_url)


@pytest.fixture
def shop(app: Flask, monkeypatch: pytest.MonkeyPatch) -> Iterator[Shop]:
    provider = ScriptedProvider()
    monkeypatch.setitem(app.extensions, "payment_provider", provider)
    with app.extensions["db_sessions"]() as db:
        db.execute(text("TRUNCATE users, products CASCADE"))
        db.commit()
        yield Shop(app, db, provider)

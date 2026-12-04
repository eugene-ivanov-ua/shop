from flask import Flask, current_app, g
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session, sessionmaker


def init_app(app: Flask, url: str | URL) -> None:
    # Rows stay readable after a commit without a new transaction,
    # so no connection is held while the payment provider is called.
    app.extensions["db_sessions"] = sessionmaker(create_engine(url), expire_on_commit=False)
    app.teardown_appcontext(_close_session)


def session() -> Session:
    if "db_session" not in g:
        g.db_session = current_app.extensions["db_sessions"]()
    return g.db_session


def _close_session(_error: BaseException | None) -> None:
    opened = g.pop("db_session", None)
    if opened is not None:
        opened.close()

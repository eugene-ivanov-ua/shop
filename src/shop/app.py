import logging
import os

from flask import Flask
from sqlalchemy import URL

from shop import api, database
from shop.payment_provider import MockPaymentProvider


def create_app(database_url: str | URL | None = None) -> Flask:
    logging.basicConfig(level=logging.INFO)
    app = Flask(__name__)
    database.init_app(app, database_url or os.environ["DATABASE_URL"])
    app.extensions["payment_provider"] = MockPaymentProvider()
    app.register_blueprint(api.blueprint)
    return app

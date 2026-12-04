import json
import uuid
from http import HTTPStatus

from flask import Blueprint, Response, abort, current_app, request
from werkzeug.exceptions import HTTPException

from shop import database
from shop.checkout import Checkout
from shop.models import Payment, PaymentStatus
from shop.refusals import Refusal
from shop.total_service import SqlTotalService

blueprint = Blueprint("api", __name__)

PAYMENT_HTTP_STATUS = {
    PaymentStatus.SUCCEEDED: 201,
    PaymentStatus.PENDING: 202,
    PaymentStatus.FAILED: 402,
}


@blueprint.post("/carts/<uuid:cart_id>/payments")
def start_payment(cart_id: uuid.UUID) -> tuple[dict, int]:
    user_id = user_id_from_header()
    card_id = card_id_from_body()
    session = database.session()
    checkout = Checkout(
        session, current_app.extensions["payment_provider"], SqlTotalService(session)
    )
    payment = checkout.pay(user_id=user_id, cart_id=cart_id, card_id=card_id)
    return payment_body(payment), PAYMENT_HTTP_STATUS[payment.status]


@blueprint.app_errorhandler(Refusal)
def refused(refusal: Refusal) -> tuple[dict, int]:
    return error_body(refusal.code, refusal.message), refusal.http_status


@blueprint.app_errorhandler(HTTPException)
def http_error(error: HTTPException) -> Response:
    response = error.get_response()
    response.data = json.dumps(error_body(HTTPStatus(error.code).name.lower(), error.description))
    response.content_type = "application/json"
    return response


def user_id_from_header() -> uuid.UUID:
    """Header X-User-Id stands in for the shop's authentication."""
    user_id = to_uuid(request.headers.get("X-User-Id"))
    if user_id is None:
        abort(401, "X-User-Id header must hold a user id.")
    return user_id


def card_id_from_body() -> uuid.UUID | None:
    body = request.get_json() if request.get_data() else {}
    if not isinstance(body, dict):
        abort(400, "Request body must be a JSON object.")
    if body.get("card_id") is None:
        return None
    card_id = to_uuid(body["card_id"])
    if card_id is None:
        abort(400, "card_id must be a UUID.")
    return card_id


def to_uuid(value: object) -> uuid.UUID | None:
    try:
        return uuid.UUID(value) if isinstance(value, str) else None
    except ValueError:
        return None


def payment_body(payment: Payment) -> dict:
    return {
        "id": payment.id,
        "cart_id": payment.cart_id,
        "card_id": payment.card_id,
        "status": payment.status,
        "amount": payment.amount,
        "currency": payment.currency,
        "failure_code": payment.failure_code,
        "created_at": payment.created_at.isoformat(),
    }


def error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}

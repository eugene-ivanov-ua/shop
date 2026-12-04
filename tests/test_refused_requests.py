import uuid

import pytest
from sqlalchemy import func, select

from shop.models import CartStatus, Payment
from tests.driver import Item

VALID_HEADERS = {"X-User-Id": str(uuid.uuid4())}


@pytest.mark.parametrize(
    ("cart_fields", "outcome"),
    [
        pytest.param(
            {"status": CartStatus.CHECKED_OUT}, (409, "cart_not_active"), id="checked-out cart"
        ),
        pytest.param(
            {"status": CartStatus.ABANDONED}, (409, "cart_not_active"), id="abandoned cart"
        ),
        pytest.param({"items": ()}, (422, "nothing_to_pay"), id="empty cart"),
        pytest.param({"items": (Item(1, "0.00"),)}, (422, "nothing_to_pay"), id="zero total"),
        pytest.param(
            {"items": (Item(1, "45.00", "USD"), Item(1, "30.00", "EUR"))},
            (422, "mixed_currencies"),
            id="two currencies",
        ),
        pytest.param({"default_card": False}, (422, "card_not_found"), id="no default card"),
    ],
)
def test_unpayable_cart_is_refused(shop, cart_fields, outcome):
    cart = shop.cart(**cart_fields)

    assert shop.pay(cart).outcome == outcome
    assert shop.provider.charges == []
    assert shop.db.scalar(select(func.count()).select_from(Payment)) == 0


def test_cart_of_another_user_is_not_found(shop):
    cart = shop.cart()
    stranger = shop.cart()

    assert shop.pay(cart, user_id=stranger.user_id).outcome == (404, "cart_not_found")
    assert shop.provider.charges == []


def test_card_of_another_user_is_refused(shop):
    cart = shop.cart()
    stranger = shop.cart()
    stranger_card = shop.card(stranger.user_id)

    refused = shop.pay(cart, card_id=stranger_card.id)

    assert refused.outcome == (422, "card_not_found")
    assert shop.provider.charges == []


@pytest.mark.parametrize(
    ("headers", "arguments", "outcome"),
    [
        pytest.param({}, {}, (401, "unauthorized"), id="no user id"),
        pytest.param(
            {"X-User-Id": "not-a-uuid"}, {}, (401, "unauthorized"), id="user id not a UUID"
        ),
        pytest.param(
            VALID_HEADERS,
            {"json": {"card_id": "not-a-uuid"}},
            (400, "bad_request"),
            id="card id not a UUID",
        ),
        pytest.param(
            VALID_HEADERS, {"json": {"card_id": 7}}, (400, "bad_request"), id="card id not a string"
        ),
        pytest.param(
            VALID_HEADERS,
            {"json": ["not", "an", "object"]},
            (400, "bad_request"),
            id="body not an object",
        ),
        pytest.param(
            VALID_HEADERS,
            {"data": "{", "content_type": "application/json"},
            (400, "bad_request"),
            id="body not JSON",
        ),
        pytest.param(
            VALID_HEADERS,
            {"data": '{"card_id": null}', "content_type": "application/x-www-form-urlencoded"},
            (415, "unsupported_media_type"),
            id="body without JSON content type",
        ),
    ],
)
def test_malformed_request_is_rejected(shop, headers, arguments, outcome):
    response = shop.client.post(f"/carts/{uuid.uuid4()}/payments", headers=headers, **arguments)

    assert (response.status_code, response.json["error"]["code"]) == outcome
    assert response.json["error"]["message"]
    assert shop.provider.charges == []


def test_non_uuid_cart_id_is_not_found(shop):
    response = shop.client.post("/carts/not-a-uuid/payments", headers=VALID_HEADERS)

    assert (response.status_code, response.json["error"]["code"]) == (404, "not_found")
    assert shop.provider.charges == []

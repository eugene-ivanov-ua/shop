from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from shop.models import Payment, PaymentStatus
from shop.money import Money


@pytest.mark.parametrize(
    ("second", "constraint"),
    [
        pytest.param({}, "uq_payments_live_per_cart", id="second live payment for cart"),
        pytest.param(
            {
                "status": PaymentStatus.FAILED,
                "failure_code": "card_declined",
                "provider_charge_id": "ch_1",
            },
            "ck_payments_charge_id_when_succeeded",
            id="charge id on failed payment",
        ),
        pytest.param(
            {"status": PaymentStatus.FAILED},
            "ck_payments_failure_code_when_failed",
            id="failed payment without failure code",
        ),
    ],
)
def test_invalid_payment_is_refused(shop, second, constraint):
    cart = shop.cart(default_card=False)
    card = shop.card(cart.user_id)
    first = {
        "cart_id": cart.id,
        "card_id": card.id,
        "money": Money(Decimal("70.00"), "USD"),
        "status": PaymentStatus.PENDING,
    }
    shop.db.add(Payment(**first))
    shop.db.flush()

    shop.db.add(Payment(**first | second))

    with pytest.raises(IntegrityError, match=constraint):
        shop.db.flush()

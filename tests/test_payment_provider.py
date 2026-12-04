from decimal import Decimal

import pytest

from shop.money import Money
from shop.payment_provider import Answer, Charged, Declined, MockPaymentProvider, NoAnswer


def charge(token: str) -> Answer:
    return MockPaymentProvider().charge(
        token=token, money=Money(Decimal("70.00"), "USD"), idempotency_key="key-1"
    )


@pytest.mark.parametrize(
    ("token", "answer"),
    [
        ("tok_test_declined", Declined("card_declined")),
        ("tok_test_insufficient_funds", Declined("insufficient_funds")),
        ("tok_test_alice_visa", Charged("ch_key-1")),
    ],
)
def test_mock_card_token_selects_answer(token, answer):
    assert charge(token) == answer


def test_mock_gives_no_answer_for_its_token():
    with pytest.raises(NoAnswer):
        charge("tok_test_no_answer")

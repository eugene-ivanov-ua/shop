from decimal import Decimal

from shop.models import CartStatus
from shop.money import Money
from shop.payment_provider import Declined, NoAnswer


class TestCharged:
    def test_default_card_is_charged_for_cart_total(self, shop):
        cart = shop.cart()

        paid = shop.pay(cart)

        assert paid.outcome == (201, "succeeded")
        assert (paid.body["amount"], paid.body["currency"]) == ("70.00", "USD")
        assert shop.provider.charges == [
            {
                "token": "tok_test_visa",
                "money": Money(Decimal("70.00"), "USD"),
                "idempotency_key": paid.body["id"],
            }
        ]

    def test_cart_is_checked_out(self, shop):
        cart = shop.cart()

        shop.pay(cart)

        assert shop.status(cart) is CartStatus.CHECKED_OUT

    def test_newest_default_card_is_charged(self, shop):
        cart = shop.cart()
        newer_card = shop.card(cart.user_id, is_default=True)

        assert shop.pay(cart).body["card_id"] == str(newer_card.id)

    def test_repeat_returns_same_payment_without_second_charge(self, shop):
        cart = shop.cart()
        other_card = shop.card(cart.user_id)

        first = shop.pay(cart)
        repeated = shop.pay(cart)
        naming_other_card = shop.pay(cart, card_id=other_card.id)

        assert repeated == naming_other_card == first
        assert len(shop.provider.charges) == 1


class TestDeclined:
    def test_payment_fails_and_cart_stays_active(self, shop):
        cart = shop.cart()
        shop.provider.answers = [Declined("card_declined")]

        declined = shop.pay(cart)

        assert declined.outcome == (402, "failed")
        assert declined.body["failure_code"] == "card_declined"
        assert shop.status(cart) is CartStatus.ACTIVE

    def test_next_request_opens_new_payment(self, shop):
        cart = shop.cart()
        other_card = shop.card(cart.user_id)
        shop.provider.answers = [Declined("card_declined")]
        declined = shop.pay(cart)

        paid = shop.pay(cart, card_id=other_card.id)

        assert paid.outcome == (201, "succeeded")
        assert paid.body["card_id"] == str(other_card.id)
        assert paid.body["id"] != declined.body["id"]


class TestNoAnswer:
    def test_payment_stays_pending_and_cart_active(self, shop, caplog):
        cart = shop.cart()
        shop.provider.answers = [NoAnswer()]

        pending = shop.pay(cart)

        assert pending.outcome == (202, "pending")
        assert shop.status(cart) is CartStatus.ACTIVE
        assert any(
            record.levelname == "WARNING" and pending.body["id"] in record.getMessage()
            for record in caplog.records
        )

    def test_repeat_finishes_payment_with_same_charge_and_card(self, shop):
        cart = shop.cart()
        other_card = shop.card(cart.user_id)
        shop.provider.answers = [NoAnswer()]
        pending = shop.pay(cart)

        finished = shop.pay(cart, card_id=other_card.id)

        assert finished.outcome == (201, "succeeded")
        assert finished.body["id"] == pending.body["id"]
        assert finished.body["card_id"] == pending.body["card_id"]
        assert {charge["idempotency_key"] for charge in shop.provider.charges} == {
            pending.body["id"]
        }

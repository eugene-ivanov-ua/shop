from shop.models import CartStatus
from shop.payment_provider import Charged, Declined


def test_request_during_charge_gets_same_payment_and_same_charge(shop):
    cart = shop.cart()
    shop.provider.during_charge = lambda: shop.pay(cart)

    first = shop.pay(cart)

    assert shop.provider.reply_during_charge == first
    assert first.outcome == (201, "succeeded")
    assert {charge["idempotency_key"] for charge in shop.provider.charges} == {first.body["id"]}


def test_answer_after_payment_finished_changes_nothing(shop):
    cart = shop.cart()
    shop.provider.answers = [Charged("ch_late"), Declined("card_declined")]
    shop.provider.during_charge = lambda: shop.pay(cart)

    late = shop.pay(cart)

    assert shop.provider.reply_during_charge.outcome == late.outcome == (402, "failed")
    assert shop.status(cart) is CartStatus.ACTIVE

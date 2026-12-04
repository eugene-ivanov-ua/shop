from dataclasses import dataclass
from typing import Protocol

from shop.money import Money


@dataclass(frozen=True)
class Charged:
    charge_id: str


@dataclass(frozen=True)
class Declined:
    code: str


type Answer = Charged | Declined


class NoAnswer(Exception):
    """Charge may or may not exist."""


class PaymentProvider(Protocol):
    def charge(self, *, token: str, money: Money, idempotency_key: str) -> Answer:
        """One idempotency key gives one charge, however many times it is sent.

        Raises `NoAnswer` when the provider gives no answer.
        """


class MockPaymentProvider(PaymentProvider):
    DECLINE_CODES = {
        "tok_test_declined": "card_declined",
        "tok_test_insufficient_funds": "insufficient_funds",
    }

    def charge(self, *, token: str, money: Money, idempotency_key: str) -> Answer:
        if token == "tok_test_no_answer":
            raise NoAnswer
        if token in self.DECLINE_CODES:
            return Declined(self.DECLINE_CODES[token])
        return Charged(f"ch_{idempotency_key}")

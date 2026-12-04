from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from shop.money import Money
from shop.payment_provider import Answer, Charged, NoAnswer, PaymentProvider


class ScriptedProvider(PaymentProvider):
    """Charges each card, unless the test lists other answers: charges take them in order."""

    def __init__(self) -> None:
        self.charges: list[dict] = []
        self.answers: list[Answer | NoAnswer] = []
        self.during_charge: Callable[[], object] | None = None
        self.reply_during_charge: object = None

    def charge(self, *, token: str, money: Money, idempotency_key: str) -> Answer:
        self.charges.append({"token": token, "money": money, "idempotency_key": idempotency_key})
        answer = self.answers.pop(0) if self.answers else Charged(f"ch_{idempotency_key}")
        if self.during_charge is not None:
            request, self.during_charge = self.during_charge, None
            # Own thread gives the request its own app context, so its own database session.
            other_thread = ThreadPoolExecutor(max_workers=1)
            self.reply_during_charge = other_thread.submit(request).result(timeout=5)
            other_thread.shutdown()
        if isinstance(answer, NoAnswer):
            raise answer
        return answer

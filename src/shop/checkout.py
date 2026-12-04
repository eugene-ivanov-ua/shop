import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.orm import Session

from shop.models import Card, Cart, CartStatus, Payment, PaymentStatus
from shop.money import Money
from shop.payment_provider import NoAnswer, PaymentProvider
from shop.refusals import (
    CardNotFound,
    CartNotActive,
    CartNotFound,
    MixedCurrencies,
    NothingToPay,
)
from shop.total_service import TotalService

logger = logging.getLogger(__name__)


class Checkout:
    def __init__(
        self, session: Session, provider: PaymentProvider, total_service: TotalService
    ) -> None:
        self.session = session
        self.provider = provider
        self.total_service = total_service

    def pay(self, *, user_id: uuid.UUID, cart_id: uuid.UUID, card_id: uuid.UUID | None) -> Payment:
        """Returned payment is pending when the provider gave no answer.

        Same call again finishes it without a second charge.
        """
        payment = self._open(user_id, cart_id, card_id)
        if payment.status is PaymentStatus.PENDING:
            self._finish(payment)
        return payment

    def _open(self, user_id: uuid.UUID, cart_id: uuid.UUID, card_id: uuid.UUID | None) -> Payment:
        with self._locked_cart(cart_id) as cart:
            if cart is None or cart.user_id != user_id:
                raise CartNotFound

            # Cart is the idempotency key: each repeated request gets its one live payment.
            live = self.session.scalar(
                select(Payment).where(
                    Payment.cart_id == cart_id,
                    Payment.status.in_([PaymentStatus.PENDING, PaymentStatus.SUCCEEDED]),
                )
            )
            if live is not None:
                return live

            if cart.status is not CartStatus.ACTIVE:
                raise CartNotActive
            payment = Payment(
                cart_id=cart_id,
                card=self._card(user_id, card_id),
                money=self._total(cart_id),
                status=PaymentStatus.PENDING,
            )
            self.session.add(payment)
        logger.info("Payment %s opened for cart %s", payment.id, cart_id)
        return payment

    def _card(self, user_id: uuid.UUID, card_id: uuid.UUID | None) -> Card:
        owned = select(Card).where(Card.user_id == user_id)
        if card_id is None:
            # Base schema lets a user have several default cards.
            chosen = owned.where(Card.is_default).order_by(Card.created_at.desc())
        else:
            chosen = owned.where(Card.id == card_id)
        card = self.session.scalar(chosen)
        if card is None:
            raise CardNotFound
        return card

    def _total(self, cart_id: uuid.UUID) -> Money:
        totals = self.total_service.totals(cart_id)
        if len(totals) > 1:
            raise MixedCurrencies
        if not totals or totals[0].amount <= 0:
            raise NothingToPay
        return totals[0]

    def _finish(self, payment: Payment) -> None:
        try:
            # No transaction is open here, and the pending row is committed:
            # a lost answer still leaves a record of the charge.
            answer = self.provider.charge(
                token=payment.card.provider_token,
                money=payment.money,
                idempotency_key=str(payment.id),
            )
        except NoAnswer:
            logger.warning("Payment %s stays pending: provider gave no answer", payment.id)
            return
        with self._locked_cart(payment.cart_id) as cart:
            self.session.refresh(payment)
            payment.record(answer)
            if payment.status is PaymentStatus.SUCCEEDED:
                cart.status = CartStatus.CHECKED_OUT
        logger.info("Payment %s finished: %s", payment.id, payment.status.value)

    @contextmanager
    def _locked_cart(self, cart_id: uuid.UUID) -> Iterator[Cart | None]:
        with self.session.begin():
            # Session may hold an older copy of this cart: the locked row replaces it.
            yield self.session.get(Cart, cart_id, with_for_update=True, populate_existing=True)

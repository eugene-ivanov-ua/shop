import uuid
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from shop.models import CartItem, Product
from shop.money import Money


class TotalService(Protocol):
    def totals(self, cart_id: uuid.UUID) -> list[Money]:
        """One total per currency of the cart's products; none for a cart with no items."""


class SqlTotalService(TotalService):
    """Stands in for the shop's total calculation service."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def totals(self, cart_id: uuid.UUID) -> list[Money]:
        totals = self.session.execute(
            select(Product.currency, func.sum(CartItem.quantity * CartItem.unit_price))
            .join(Product, Product.id == CartItem.product_id)
            .where(CartItem.cart_id == cart_id)
            .group_by(Product.currency)
        )
        return [Money(amount, currency) for currency, amount in totals]

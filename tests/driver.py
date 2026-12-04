import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import NamedTuple

from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy.orm import Session

from shop.models import Card, Cart, CartItem, CartStatus, Product, User
from tests.scripted_provider import ScriptedProvider


class Item(NamedTuple):
    quantity: int
    unit_price: str
    currency: str = "USD"


@dataclass(frozen=True)
class Reply:
    http_status: int
    body: dict

    @property
    def outcome(self) -> tuple[int, str]:
        """HTTP status with the payment's status, or with the error's code."""
        error = self.body.get("error")
        return self.http_status, error["code"] if error else self.body["status"]


class Shop:
    def __init__(self, app: Flask, db: Session, provider: ScriptedProvider) -> None:
        self.app = app
        self.db = db
        self.provider = provider

    @property
    def client(self) -> FlaskClient:
        return self.app.test_client()

    def cart(
        self,
        *,
        items: tuple[Item, ...] = (Item(1, "45.00"), Item(2, "12.50")),
        status: CartStatus = CartStatus.ACTIVE,
        default_card: bool = True,
    ) -> Cart:
        """Cart of a new user: 70.00 USD in total, unless the test lists other items."""
        user = User(id=uuid.uuid4(), email=f"{uuid.uuid4().hex}@example.com", name="Test Shopper")
        cart = Cart(id=uuid.uuid4(), user_id=user.id, status=status)
        products, cart_items = [], []
        for item in items:
            product = Product(
                id=uuid.uuid4(),
                name="Ceramic Mug",
                price=Decimal(item.unit_price),
                currency=item.currency,
            )
            products.append(product)
            cart_items.append(
                CartItem(
                    cart_id=cart.id,
                    product_id=product.id,
                    quantity=item.quantity,
                    unit_price=product.price,
                )
            )
        # Models declare no relationships between these tables, so each flush sets the insert order.
        for rows in ([user, *products], [cart], cart_items):
            self.db.add_all(rows)
            self.db.flush()
        self.db.commit()
        if default_card:
            self.card(user.id, is_default=True)
        return cart

    def card(self, user_id: uuid.UUID, *, is_default: bool = False) -> Card:
        card = Card(
            user_id=user_id,
            provider_token="tok_test_visa",
            last_four="4242",
            is_default=is_default,
        )
        self.db.add(card)
        self.db.commit()
        return card

    def pay(
        self, cart: Cart, *, user_id: uuid.UUID | None = None, card_id: uuid.UUID | None = None
    ) -> Reply:
        response = self.client.post(
            f"/carts/{cart.id}/payments",
            headers={"X-User-Id": str(user_id or cart.user_id)},
            json={"card_id": str(card_id)} if card_id else None,
        )
        return Reply(response.status_code, response.json)

    def status(self, cart: Cart) -> CartStatus:
        self.db.refresh(cart)
        return cart.status

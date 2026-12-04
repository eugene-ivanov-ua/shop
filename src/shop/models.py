import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, assert_never

from sqlalchemy import CHAR, DateTime, Enum, ForeignKey, Numeric, func
from sqlalchemy.orm import DeclarativeBase, Mapped, composite, mapped_column, relationship

from shop.money import Money
from shop.payment_provider import Answer, Charged, Declined


class CartStatus(enum.StrEnum):
    ACTIVE = "active"
    CHECKED_OUT = "checked_out"
    ABANDONED = "abandoned"


class PaymentStatus(enum.StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


UuidKey = Annotated[uuid.UUID, mapped_column(primary_key=True, default=uuid.uuid4)]
CreatedAt = Annotated[datetime, mapped_column(server_default=func.now())]
UpdatedAt = Annotated[datetime, mapped_column(server_default=func.now(), onupdate=func.now())]
Amount = Annotated[Decimal, mapped_column(Numeric(12, 2))]
Currency = Annotated[str, mapped_column(CHAR(3))]


class Base(DeclarativeBase):
    """SQL files in `migrations/` own the schema; these classes map it."""

    type_annotation_map = {
        datetime: DateTime(timezone=True),
        # Status columns are TEXT with a CHECK, and hold each member's value, not its name.
        enum.Enum: Enum(
            enum.Enum,
            native_enum=False,
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
    }


class User(Base):
    __tablename__ = "users"

    id: Mapped[UuidKey]
    email: Mapped[str]
    name: Mapped[str]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class Product(Base):
    __tablename__ = "products"

    id: Mapped[UuidKey]
    name: Mapped[str]
    price: Mapped[Amount]
    currency: Mapped[Currency] = mapped_column(server_default="USD")
    stock_quantity: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[UuidKey]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[CartStatus]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[UuidKey]
    cart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carts.id"))
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int]
    unit_price: Mapped[Amount]
    created_at: Mapped[CreatedAt]


class Card(Base):
    __tablename__ = "user_payment_methods"

    id: Mapped[UuidKey]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    provider_token: Mapped[str]
    last_four: Mapped[str | None] = mapped_column(CHAR(4))
    is_default: Mapped[bool]
    created_at: Mapped[CreatedAt]


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[UuidKey]
    cart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carts.id"))
    card_id: Mapped[uuid.UUID] = mapped_column(
        "payment_method_id", ForeignKey("user_payment_methods.id")
    )
    amount: Mapped[Amount]
    currency: Mapped[Currency]
    status: Mapped[PaymentStatus]
    provider_charge_id: Mapped[str | None]
    failure_code: Mapped[str | None]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]

    card: Mapped[Card] = relationship(lazy="joined", innerjoin=True)
    money: Mapped[Money] = composite("amount", "currency")

    def record(self, answer: Answer) -> None:
        # First answer stays: a repeat of the charge may have finished this payment already.
        if self.status is not PaymentStatus.PENDING:
            return
        match answer:
            case Charged(charge_id):
                self.status = PaymentStatus.SUCCEEDED
                self.provider_charge_id = charge_id
            case Declined(code):
                self.status = PaymentStatus.FAILED
                self.failure_code = code
            case _:
                assert_never(answer)

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.money import Money


class User(Base):
    __tablename__ = "user"
    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(unique=True)
    token_version: Mapped[int] = mapped_column(default=0, server_default="0")
    hashed_password: Mapped[str]


class Wallet(Base):
    __tablename__ = "wallet"
    __table_args__ = (
        UniqueConstraint("user_id", "name"),
        CheckConstraint(
            "balance >= 0 AND balance <= 99999999999999", name="wallet_balance_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    balance: Mapped[Decimal] = mapped_column(Money())
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)


from datetime import datetime, timezone


class Operation(Base):
    __tablename__ = "operation"
    __table_args__ = (UniqueConstraint("user_id", "request_key"),)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    request_key: Mapped[str | None]
    id: Mapped[int] = mapped_column(primary_key=True)
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallet.id"), index=True)
    kind: Mapped[str]
    amount: Mapped[Decimal] = mapped_column(Money())
    balance_after: Mapped[Decimal] = mapped_column(Money())
    description: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc)
    )

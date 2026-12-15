from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class OperationRequest(BaseModel):
    request_key: str | None = Field(default=None, min_length=1, max_length=128)
    wallet_name: str = Field(..., max_length=127)
    amount: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)
    description: str | None = Field(default=None, max_length=255)

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("Amount must be positive")
        return value

    @field_validator("wallet_name")
    @classmethod
    def wallet_name_not_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Wallet name cannot be empty")
        return value


class CreateWalletRequest(BaseModel):
    name: str = Field(..., max_length=127)
    initial_balance: Decimal = Field(
        default=Decimal("0"), ge=0, max_digits=14, decimal_places=2
    )

    @field_validator("name")
    @classmethod
    def wallet_name_not_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Wallet name cannot be empty")
        return value

    @field_validator("initial_balance")
    @classmethod
    def balance_not_negative(cls, value: Decimal) -> Decimal:
        if value < 0:
            raise ValueError("Initial balance cannot be negative")
        return value


class UserRequest(BaseModel):
    login: str = Field(..., min_length=1, max_length=127, pattern=r"^\S+$")
    password: str = Field(..., min_length=8, max_length=128)


class UserResponse(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    login: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class WalletResponse(BaseModel):
    id: int
    name: str
    balance: Decimal


class WalletCreatedResponse(BaseModel):
    message: str
    wallet: str
    balance: Decimal


class BalanceResponse(BaseModel):
    wallet: str
    balance: Decimal


class TotalBalanceResponse(BaseModel):
    total_balance: Decimal


class OperationResult(BaseModel):
    message: str
    wallet: str
    amount: Decimal
    description: str | None
    new_balance: Decimal


from datetime import datetime


class OperationResponse(BaseModel):
    id: int
    wallet: str
    kind: str
    amount: Decimal
    balance_after: Decimal
    description: str | None
    created_at: datetime

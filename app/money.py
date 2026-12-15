from decimal import Decimal

from sqlalchemy import BigInteger
from sqlalchemy.types import TypeDecorator


class Money(TypeDecorator):
    impl = BigInteger
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        value = Decimal(str(value)) * 100
        if value != value.to_integral_value():
            raise ValueError("Money requires at most two decimal places")
        return int(value)

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value) / 100

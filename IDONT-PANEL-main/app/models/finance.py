from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FinanceOrderCreate(BaseModel):
    volume_gb: Decimal = Field(gt=0, le=Decimal("100000000"), max_digits=14, decimal_places=3)
    customer_count: int = Field(default=1, ge=0, le=10_000_000)
    amount: int = Field(ge=0, le=10**15, description="Received amount in the configured currency's smallest unit")
    unit_price_snapshot: int | None = Field(default=None, ge=0, le=10**12)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("occurred_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class FinanceCostCreate(BaseModel):
    category: Literal["server", "traffic", "other"]
    title: str = Field(min_length=1, max_length=160)
    amount: int = Field(ge=0, le=10**15)
    due_at: datetime | None = None
    paid_amount: int = Field(default=0, ge=0, le=10**15)
    payment_period: Literal["one_time", "monthly", "quarterly", "yearly"] = "one_time"
    supplier: str | None = Field(default=None, max_length=160)
    quantity_gb: Decimal | None = Field(default=None, gt=0, le=Decimal("100000000"), max_digits=14, decimal_places=3)
    unit_price: int | None = Field(default=None, ge=0, le=10**12)
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("paid_amount")
    @classmethod
    def paid_not_exceed_amount(cls, value: int, info):
        amount = info.data.get("amount")
        if amount is not None and value > amount:
            raise ValueError("paid_amount cannot exceed amount")
        return value


class FinanceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(default_factory=lambda: str(uuid4()))
    kind: Literal["order", "cost"]
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    data: dict

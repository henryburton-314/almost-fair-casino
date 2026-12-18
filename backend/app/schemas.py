import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.engine.payout import validate_selection


def _require_int(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("must be an integer")
    return value


class AuthRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Username must be text.")
        normalized = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{3,20}", normalized):
            raise ValueError("Username must be 3 to 20 letters, numbers, or underscores.")
        return normalized

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        if not isinstance(value, str) or not 8 <= len(value) <= 72:
            raise ValueError("Password must be 8 to 72 characters.")
        return value


class BetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    round_id: int
    bet_type: Literal["A", "B", "C"]
    units: int
    magic_number: int | None = None
    supermagic_number: int | None = None
    normal_magic_number: int | None = None
    idempotency_key: str

    @field_validator(
        "round_id",
        "units",
        "magic_number",
        "supermagic_number",
        "normal_magic_number",
        mode="before",
    )
    @classmethod
    def integers_only(cls, value):
        return _require_int(value)

    @field_validator("idempotency_key")
    @classmethod
    def check_key(cls, value: str) -> str:
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{8,80}", value):
            raise ValueError("Idempotency key must be 8 to 80 url-safe characters.")
        return value

    @model_validator(mode="after")
    def check_combination(self):
        validate_selection(
            self.bet_type,
            self.units,
            self.magic_number,
            self.supermagic_number,
            self.normal_magic_number,
            max_units=10_000,
        )
        return self


class RefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=8, max_length=500)

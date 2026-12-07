import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=80, examples=["client_demo"])
    password: str = Field(..., min_length=4, max_length=128, examples=["Pass123!"])


class UserProfileUpdateRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120, examples=["driver@example.ru"])
    phone: str = Field(..., min_length=7, max_length=30, examples=["+79991234567"])

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("Некорректный формат e-mail")
        return value.strip()

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = re.sub(r"[\s\-()]", "", value)
        if not re.fullmatch(r"\+?\d{7,15}", cleaned):
            raise ValueError("Некорректный номер телефона")
        return cleaned


class UserCreateRequest(BaseModel):
    tenant_id: int = Field(..., gt=0, examples=[1])
    username: str = Field(..., min_length=2, max_length=80, examples=["new_driver"])
    password: str = Field(..., min_length=4, max_length=128, examples=["Secret123!"])
    role: Literal["client", "operator", "admin"] = Field(default="client", examples=["client"])
    email: str = Field(..., min_length=5, max_length=120, examples=["new@example.ru"])
    phone: str = Field(..., min_length=7, max_length=30, examples=["+79997654321"])


class RentalServiceToggleRequest(BaseModel):
    enabled: bool | None = Field(default=None, examples=[True])
    blocked: bool | None = Field(default=None, examples=[False])

    @model_validator(mode="after")
    def validate_any_flag(self) -> "RentalServiceToggleRequest":
        if self.enabled is None and self.blocked is None:
            raise ValueError("Необходимо указать 'enabled' или 'blocked'")
        return self


class CarCreateRequest(BaseModel):
    tenant_id: int = Field(..., gt=0, examples=[1])
    model_name: str = Field(..., min_length=2, max_length=120, examples=["Hyundai Solaris"])
    plate_number: str = Field(..., min_length=3, max_length=30, examples=["А123ВС77"])
    hourly_rate: float = Field(..., gt=0, le=100000, examples=[250.0])


class CarStatusUpdateRequest(BaseModel):
    status: Literal["свободен", "забронирован", "в аренде"] = Field(
        ..., examples=["в аренде"]
    )


class BookingCreateRequest(BaseModel):
    user_id: int = Field(..., gt=0, examples=[2])
    car_id: int = Field(..., gt=0, examples=[1])
    hours: int = Field(..., ge=1, le=720, examples=[6])
    prepayment_amount: float = Field(..., ge=0, examples=[500.0])

    @model_validator(mode="after")
    def validate_prepayment(self) -> "BookingCreateRequest":
        if self.prepayment_amount < 0:
            raise ValueError("Предоплата не может быть отрицательной")
        return self


class PaymentCreateRequest(BaseModel):
    user_id: int = Field(..., gt=0, examples=[2])
    booking_id: int | None = Field(default=None, gt=0, examples=[1])
    amount: float = Field(..., gt=0, le=1000000, examples=[1500.0])
    provider: str = Field(default="acquiring_mock", min_length=2, max_length=50, examples=["sbp_mock"])


class DebtControlRequest(BaseModel):
    debt_amount: float = Field(..., ge=0, le=1000000, examples=[1200.0])
    block_user: bool = Field(default=False, examples=[True])


class TenantCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120, examples=["CityFleet West"])
    daily_subscription: float = Field(default=500.0, ge=0, examples=[500.0])
    connected_cars_count: int = Field(default=5, ge=0, examples=[5])
    automation_scenarios_count: int = Field(default=3, ge=0, examples=[3])
    connected_sensors_count: int = Field(default=10, ge=0, examples=[10])


class TenantTariffUpdateRequest(BaseModel):
    daily_subscription: float = Field(..., ge=0, examples=[600.0])
    connected_cars_count: int = Field(..., ge=0, examples=[8])
    automation_scenarios_count: int = Field(..., ge=0, examples=[4])
    connected_sensors_count: int = Field(..., ge=0, examples=[16])

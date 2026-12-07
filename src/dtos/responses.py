from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    authenticated: bool = Field(examples=[True])
    user_id: int = Field(examples=[2])
    username: str = Field(examples=["client_demo"])
    role: str = Field(examples=["client"])
    email: str = Field(examples=["client@arenda.local"])
    phone: str = Field(examples=["+79001112233"])
    tenant_id: int = Field(examples=[1])


class UserResponse(ORMModel):
    id: int = Field(examples=[2])
    tenant_id: int = Field(examples=[1])
    username: str = Field(examples=["client_demo"])
    role: str = Field(examples=["client"])
    email: str = Field(examples=["client@arenda.local"])
    phone: str = Field(examples=["+79001112233"])
    is_blocked: bool = Field(examples=[False])
    rental_service_enabled: bool = Field(examples=[True])
    rental_service_blocked: bool = Field(examples=[False])
    debt_amount: float = Field(examples=[0.0])


class CarResponse(ORMModel):
    id: int = Field(examples=[1])
    tenant_id: int = Field(examples=[1])
    model_name: str = Field(examples=["Kia Rio"])
    plate_number: str = Field(examples=["К404МН77"])
    hourly_rate: float = Field(examples=[220.0])
    status: str = Field(examples=["свободен"])


class BookingResponse(ORMModel):
    id: int = Field(examples=[1])
    user_id: int = Field(examples=[2])
    car_id: int = Field(examples=[1])
    hours: int = Field(examples=[4])
    prepayment_amount: float = Field(examples=[400.0])
    total_amount: float = Field(examples=[880.0])
    status: str = Field(examples=["confirmed"])
    created_at: datetime


class PaymentResponse(ORMModel):
    id: int = Field(examples=[1])
    user_id: int = Field(examples=[2])
    booking_id: int | None = Field(examples=[1])
    amount: float = Field(examples=[880.0])
    provider: str = Field(examples=["acquiring_mock"])
    status: str = Field(examples=["confirmed"])
    created_at: datetime


class PhotoRecordResponse(ORMModel):
    id: int = Field(examples=[1])
    user_id: int = Field(examples=[2])
    car_id: int = Field(examples=[1])
    stage: str = Field(examples=["handover"])
    filename: str = Field(examples=["handover_car1_sample.jpg"])
    notes: str = Field(examples=["Кузов без царапин"])
    created_at: datetime


class NotificationResponse(ORMModel):
    id: int = Field(examples=[1])
    user_id: int = Field(examples=[2])
    message: str = Field(examples=["Бронь #1 подтверждена"])
    is_read: bool = Field(examples=[False])
    created_at: datetime


class TariffCalculationResponse(BaseModel):
    tenant_id: int = Field(examples=[1])
    tenant_name: str = Field(examples=["MetroFleet Moscow"])
    daily_subscription: float = Field(examples=[500.0])
    cars_cost: float = Field(examples=[1750.0])
    scenarios_cost: float = Field(examples=[150.0])
    sensors_cost: float = Field(examples=[250.0])
    total_daily_cost: float = Field(examples=[2650.0])


class TenantResponse(ORMModel):
    id: int = Field(examples=[1])
    name: str = Field(examples=["MetroFleet Moscow"])
    is_blocked: bool = Field(examples=[False])
    daily_subscription: float = Field(examples=[500.0])
    connected_cars_count: int = Field(examples=[5])
    automation_scenarios_count: int = Field(examples=[3])
    connected_sensors_count: int = Field(examples=[10])
    created_at: datetime


class SystemStatusResponse(BaseModel):
    service_name: str = Field(examples=["arenda_avto"])
    status: str = Field(examples=["operational"])
    tenants_total: int = Field(examples=[1])
    cars_total: int = Field(examples=[4])
    cars_free: int = Field(examples=[3])
    cars_reserved: int = Field(examples=[1])
    cars_in_rent: int = Field(examples=[0])
    active_bookings: int = Field(examples=[1])
    payments_total: int = Field(examples=[1])
    total_debts: float = Field(examples=[0.0])

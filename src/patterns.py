from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.exceptions import ConflictError

ALLOWED_CAR_STATUSES = ("свободен", "забронирован", "в аренде")

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "свободен": {"забронирован", "в аренде", "свободен"},
    "забронирован": {"в аренде", "свободен", "забронирован"},
    "в аренде": {"свободен", "в аренде"},
}


class CarStatusTransitionPolicy:
    @staticmethod
    def validate_transition(current_status: str, next_status: str) -> None:
        if next_status not in ALLOWED_CAR_STATUSES:
            raise ConflictError(f"Неизвестный статус автомобиля: {next_status}")
        allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
        if next_status not in allowed:
            raise ConflictError(
                f"Недопустимый переход статуса автомобиля с '{current_status}' на '{next_status}'"
            )


@dataclass(frozen=True)
class TariffBreakdown:
    daily_subscription: float
    cars_cost: float
    scenarios_cost: float
    sensors_cost: float
    total_daily_cost: float


class TariffStrategy(ABC):
    @abstractmethod
    def calculate(
        self,
        daily_subscription: float,
        cars_count: int,
        scenarios_count: int,
        sensors_count: int,
    ) -> TariffBreakdown:
        pass


class CreditResourceTariffStrategy(TariffStrategy):
    def __init__(
        self,
        car_rate: float = 350.0,
        scenario_rate: float = 50.0,
        sensor_rate: float = 25.0,
    ) -> None:
        self.car_rate = car_rate
        self.scenario_rate = scenario_rate
        self.sensor_rate = sensor_rate

    def calculate(
        self,
        daily_subscription: float,
        cars_count: int,
        scenarios_count: int,
        sensors_count: int,
    ) -> TariffBreakdown:
        cars_cost = round(cars_count * self.car_rate, 2)
        scenarios_cost = round(scenarios_count * self.scenario_rate, 2)
        sensors_cost = round(sensors_count * self.sensor_rate, 2)
        total = round(daily_subscription + cars_cost + scenarios_cost + sensors_cost, 2)
        return TariffBreakdown(
            daily_subscription=round(daily_subscription, 2),
            cars_cost=cars_cost,
            scenarios_cost=scenarios_cost,
            sensors_cost=sensors_cost,
            total_daily_cost=total,
        )


class NotificationObserver(ABC):
    @abstractmethod
    def notify(self, user_id: int, message: str) -> None:
        pass


class FactoryRegistry:
    @staticmethod
    def create_tariff_strategy(
        model_name: str = "credit",
        car_rate: float = 350.0,
        scenario_rate: float = 50.0,
        sensor_rate: float = 25.0,
    ) -> TariffStrategy:
        if model_name == "credit":
            return CreditResourceTariffStrategy(
                car_rate=car_rate,
                scenario_rate=scenario_rate,
                sensor_rate=sensor_rate,
            )
        raise ConflictError(f"Неизвестная модель тарификации: {model_name}")

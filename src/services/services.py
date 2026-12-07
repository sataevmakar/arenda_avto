import hashlib
from pathlib import Path

from src.config import Settings, get_settings
from src.dtos.requests import (
    BookingCreateRequest,
    CarCreateRequest,
    DebtControlRequest,
    LoginRequest,
    PaymentCreateRequest,
    RentalServiceToggleRequest,
    TenantCreateRequest,
    TenantTariffUpdateRequest,
    UserCreateRequest,
    UserProfileUpdateRequest,
)
from src.exceptions import ConflictError, NotFoundError, ValidationDomainError
from src.models.models import Booking, Car, Notification, Payment, PhotoRecord, Tenant, User
from src.patterns import (
    CarStatusTransitionPolicy,
    FactoryRegistry,
    NotificationObserver,
    TariffBreakdown,
)
from src.uow import UnitOfWork


def hash_password(raw_password: str) -> str:
    return hashlib.sha256(raw_password.encode("utf-8")).hexdigest()


class WebNotificationObserver(NotificationObserver):
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    def notify(self, user_id: int, message: str) -> None:
        self.uow.notifications.add(Notification(user_id=user_id, message=message, is_read=False))


class AuthAndUserService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow
        self.notifier = WebNotificationObserver(uow)

    def authenticate(self, payload: LoginRequest) -> User:
        user = self.uow.users.get_by_username(payload.username)
        if not user or user.password_hash != hash_password(payload.password):
            raise ValidationDomainError("Неверный логин или пароль")
        if user.is_blocked:
            raise ConflictError("Учётная запись заблокирована")
        return user

    def get_user(self, user_id: int) -> User:
        user = self.uow.users.get_by_id(user_id)
        if not user:
            raise NotFoundError(f"Пользователь с ID {user_id} не найден")
        return user

    def create_user(self, payload: UserCreateRequest) -> User:
        tenant = self.uow.tenants.get_by_id(payload.tenant_id)
        if not tenant:
            raise NotFoundError(f"Тенант с ID {payload.tenant_id} не найден")
        if self.uow.users.get_by_username(payload.username):
            raise ConflictError(f"Логин '{payload.username}' уже занят")
        user = User(
            tenant_id=payload.tenant_id,
            username=payload.username,
            password_hash=hash_password(payload.password),
            role=payload.role,
            email=payload.email,
            phone=payload.phone,
        )
        created = self.uow.users.add(user)
        self.notifier.notify(created.id, f"Создан профиль пользователя {created.username}")
        return created

    def delete_user(self, user_id: int) -> None:
        user = self.get_user(user_id)
        self.uow.users.delete(user)

    def update_profile(self, user_id: int, payload: UserProfileUpdateRequest) -> User:
        user = self.get_user(user_id)
        user.email = payload.email
        user.phone = payload.phone
        self.notifier.notify(user.id, "Контактные данные профиля успешно обновлены")
        return user

    def toggle_block(self, user_id: int, blocked: bool) -> User:
        user = self.get_user(user_id)
        user.is_blocked = blocked
        state_text = "заблокирован" if blocked else "разблокирован"
        self.notifier.notify(user.id, f"Профиль клиента {state_text}")
        return user

    def configure_rental_service(self, user_id: int, payload: RentalServiceToggleRequest) -> User:
        user = self.get_user(user_id)
        if payload.enabled is not None:
            user.rental_service_enabled = payload.enabled
        if payload.blocked is not None:
            user.rental_service_blocked = payload.blocked
        self.notifier.notify(
            user.id,
            f"Параметры услуги аренды обновлены: подключена={user.rental_service_enabled}, заблокирована={user.rental_service_blocked}",
        )
        return user


class FleetAndBookingService:
    def __init__(self, uow: UnitOfWork, settings: Settings | None = None) -> None:
        self.uow = uow
        self.settings = settings or get_settings()
        self.notifier = WebNotificationObserver(uow)

    def list_cars(self) -> list[Car]:
        return self.uow.cars.list_all()

    def add_car(self, payload: CarCreateRequest) -> Car:
        tenant = self.uow.tenants.get_by_id(payload.tenant_id)
        if not tenant:
            raise NotFoundError(f"Тенант с ID {payload.tenant_id} не найден")
        if self.uow.cars.get_by_plate(payload.plate_number):
            raise ConflictError(f"Автомобиль с номером '{payload.plate_number}' уже существует")
        car = Car(
            tenant_id=payload.tenant_id,
            model_name=payload.model_name,
            plate_number=payload.plate_number,
            hourly_rate=payload.hourly_rate,
            status="свободен",
        )
        return self.uow.cars.add(car)

    def delete_car(self, car_id: int) -> None:
        car = self.uow.cars.get_by_id(car_id)
        if not car:
            raise NotFoundError(f"Автомобиль с ID {car_id} не найден")
        if car.status == "в аренде":
            raise ConflictError("Нельзя удалить автомобиль, находящийся в аренде")
        self.uow.cars.delete(car)

    def change_car_status(self, car_id: int, next_status: str) -> Car:
        car = self.uow.cars.get_by_id(car_id)
        if not car:
            raise NotFoundError(f"Автомобиль с ID {car_id} не найден")
        CarStatusTransitionPolicy.validate_transition(car.status, next_status)
        car.status = next_status
        return car

    def create_booking(self, payload: BookingCreateRequest) -> Booking:
        user = self.uow.users.get_by_id(payload.user_id)
        if not user:
            raise NotFoundError(f"Пользователь с ID {payload.user_id} не найден")
        if user.is_blocked or user.rental_service_blocked or not user.rental_service_enabled:
            raise ConflictError("Клиент не может оформить бронь: услуга недоступна или заблокирована")
        if user.debt_amount > 0:
            raise ConflictError(f"Бронирование недоступно при непогашенном долге {user.debt_amount:.2f} руб.")

        car = self.uow.cars.get_by_id(payload.car_id)
        if not car:
            raise NotFoundError(f"Автомобиль с ID {payload.car_id} не найден")
        if car.status != "свободен":
            raise ConflictError(f"Автомобиль недоступен для бронирования (текущий статус: '{car.status}')")

        total_amount = round(car.hourly_rate * payload.hours, 2)
        if payload.prepayment_amount > total_amount:
            raise ValidationDomainError("Предоплата не может превышать полную стоимость аренды")

        CarStatusTransitionPolicy.validate_transition(car.status, "забронирован")
        car.status = "забронирован"

        booking = Booking(
            user_id=user.id,
            car_id=car.id,
            hours=payload.hours,
            prepayment_amount=round(payload.prepayment_amount, 2),
            total_amount=total_amount,
            status="confirmed",
        )
        created = self.uow.bookings.add(booking)
        if payload.prepayment_amount > 0:
            self.uow.payments.add(
                Payment(
                    user_id=user.id,
                    booking_id=created.id,
                    amount=round(payload.prepayment_amount, 2),
                    provider="acquiring_prepay",
                    status="confirmed",
                )
            )
        self.notifier.notify(
            user.id,
            f"Бронь #{created.id} на {car.model_name} ({car.plate_number}) подтверждена на {payload.hours} ч.",
        )
        return created

    def cancel_booking(self, booking_id: int) -> Booking:
        booking = self.uow.bookings.get_by_id(booking_id)
        if not booking:
            raise NotFoundError(f"Бронирование #{booking_id} не найдено")
        if booking.status == "cancelled":
            raise ConflictError("Бронирование уже отменено")
        if booking.status == "completed":
            raise ConflictError("Нельзя отменить завершённую аренду")

        booking.status = "cancelled"
        car = self.uow.cars.get_by_id(booking.car_id)
        if car and car.status in {"забронирован", "в аренде"}:
            car.status = "свободен"
        self.notifier.notify(booking.user_id, f"Бронирование #{booking.id} отменено")
        return booking

    def handover_car(self, booking_id: int) -> Booking:
        booking = self.uow.bookings.get_by_id(booking_id)
        if not booking:
            raise NotFoundError(f"Бронирование #{booking_id} не найдено")
        car = self.uow.cars.get_by_id(booking.car_id)
        if not car:
            raise NotFoundError(f"Автомобиль #{booking.car_id} не найден")
        CarStatusTransitionPolicy.validate_transition(car.status, "в аренде")
        car.status = "в аренде"
        booking.status = "active"
        self.notifier.notify(booking.user_id, f"Автомобиль {car.model_name} выдан в аренду")
        return booking

    def return_car(self, booking_id: int, extra_fee: float = 0.0) -> Booking:
        if extra_fee < 0:
            raise ValidationDomainError("Доплата не может быть отрицательной")
        booking = self.uow.bookings.get_by_id(booking_id)
        if not booking:
            raise NotFoundError(f"Бронирование #{booking_id} не найдено")
        car = self.uow.cars.get_by_id(booking.car_id)
        if not car:
            raise NotFoundError(f"Автомобиль #{booking.car_id} не найден")

        CarStatusTransitionPolicy.validate_transition(car.status, "свободен")
        car.status = "свободен"
        booking.status = "completed"
        booking.total_amount = round(booking.total_amount + extra_fee, 2)
        if extra_fee > 0:
            user = self.uow.users.get_by_id(booking.user_id)
            if user:
                user.debt_amount = round(user.debt_amount + extra_fee, 2)
        self.notifier.notify(
            booking.user_id,
            f"Аренда по брони #{booking.id} завершена. Итого: {booking.total_amount:.2f} руб.",
        )
        return booking

    def save_photo(
        self,
        user_id: int,
        car_id: int,
        stage: str,
        filename: str,
        content: bytes,
        notes: str = "",
    ) -> PhotoRecord:
        if stage not in {"handover", "return"}:
            raise ValidationDomainError("Этап фотофиксации должен быть 'handover' или 'return'")
        if not content:
            raise ValidationDomainError("Файл фотографии пуст")
        user = self.uow.users.get_by_id(user_id)
        if not user:
            raise NotFoundError(f"Пользователь #{user_id} не найден")
        car = self.uow.cars.get_by_id(car_id)
        if not car:
            raise NotFoundError(f"Автомобиль #{car_id} не найден")

        safe_name = Path(filename).name or "photo.bin"
        target_dir = self.settings.ensure_upload_path()
        stored_name = f"{stage}_u{user_id}_c{car_id}_{len(self.uow.photos.list_all()) + 1}_{safe_name}"
        target_path = target_dir / stored_name
        target_path.write_bytes(content)

        record = PhotoRecord(
            user_id=user_id,
            car_id=car_id,
            stage=stage,
            filename=stored_name,
            notes=notes.strip(),
        )
        created = self.uow.photos.add(record)
        self.notifier.notify(
            user_id, f"Добавлено фото ({stage}) для автомобиля {car.model_name}: {stored_name}"
        )
        return created

    def get_photo_path(self, photo_id: int) -> tuple[PhotoRecord, Path]:
        record = self.uow.photos.get_by_id(photo_id)
        if not record:
            raise NotFoundError(f"Фотография #{photo_id} не найдена")
        path = self.settings.ensure_upload_path() / record.filename
        if not path.exists():
            raise NotFoundError("Файл фотографии отсутствует на диске")
        return record, path

    def manage_debt(self, user_id: int, payload: DebtControlRequest) -> User:
        user = self.uow.users.get_by_id(user_id)
        if not user:
            raise NotFoundError(f"Пользователь #{user_id} не найден")
        user.debt_amount = round(payload.debt_amount, 2)
        user.is_blocked = payload.block_user
        self.notifier.notify(
            user.id,
            f"Контроль задолженности: долг {user.debt_amount:.2f} руб., блокировка={user.is_blocked}",
        )
        return user


class PaymentAndTenantService:
    def __init__(self, uow: UnitOfWork, settings: Settings | None = None) -> None:
        self.uow = uow
        self.settings = settings or get_settings()
        self.notifier = WebNotificationObserver(uow)
        self.tariff_strategy = FactoryRegistry.create_tariff_strategy(
            model_name="credit",
            car_rate=self.settings.car_daily_rate,
            scenario_rate=self.settings.scenario_daily_rate,
            sensor_rate=self.settings.sensor_daily_rate,
        )

    def create_payment(self, payload: PaymentCreateRequest) -> Payment:
        user = self.uow.users.get_by_id(payload.user_id)
        if not user:
            raise NotFoundError(f"Пользователь #{payload.user_id} не найден")
        if payload.booking_id is not None and not self.uow.bookings.get_by_id(payload.booking_id):
            raise NotFoundError(f"Бронирование #{payload.booking_id} не найдено")
        payment = Payment(
            user_id=payload.user_id,
            booking_id=payload.booking_id,
            amount=round(payload.amount, 2),
            provider=payload.provider,
            status="pending",
        )
        created = self.uow.payments.add(payment)
        self.notifier.notify(user.id, f"Создан платёж #{created.id} на сумму {created.amount:.2f} руб.")
        return created

    def confirm_payment(self, payment_id: int) -> Payment:
        payment = self.uow.payments.get_by_id(payment_id)
        if not payment:
            raise NotFoundError(f"Платёж #{payment_id} не найден")
        if payment.status == "cancelled":
            raise ConflictError("Нельзя подтвердить отменённый платёж")
        payment.status = "confirmed"
        user = self.uow.users.get_by_id(payment.user_id)
        if user and user.debt_amount > 0:
            user.debt_amount = max(0.0, round(user.debt_amount - payment.amount, 2))
            if user.debt_amount == 0:
                user.is_blocked = False
        if user:
            self.notifier.notify(user.id, f"Платёж #{payment.id} ({payment.amount:.2f} руб.) подтверждён")
        return payment

    def cancel_payment(self, payment_id: int) -> Payment:
        payment = self.uow.payments.get_by_id(payment_id)
        if not payment:
            raise NotFoundError(f"Платёж #{payment_id} не найден")
        payment.status = "cancelled"
        return payment

    def delete_payment(self, payment_id: int) -> None:
        payment = self.uow.payments.get_by_id(payment_id)
        if not payment:
            raise NotFoundError(f"Платёж #{payment_id} не найден")
        self.uow.payments.delete(payment)

    def create_tenant(self, payload: TenantCreateRequest) -> Tenant:
        if self.uow.tenants.get_by_name(payload.name):
            raise ConflictError(f"Тенант с именем '{payload.name}' уже существует")
        tenant = Tenant(
            name=payload.name,
            daily_subscription=payload.daily_subscription,
            connected_cars_count=payload.connected_cars_count,
            automation_scenarios_count=payload.automation_scenarios_count,
            connected_sensors_count=payload.connected_sensors_count,
        )
        return self.uow.tenants.add(tenant)

    def delete_tenant(self, tenant_id: int) -> None:
        tenant = self.uow.tenants.get_by_id(tenant_id)
        if not tenant:
            raise NotFoundError(f"Тенант #{tenant_id} не найден")
        self.uow.tenants.delete(tenant)

    def set_tenant_block(self, tenant_id: int, blocked: bool) -> Tenant:
        tenant = self.uow.tenants.get_by_id(tenant_id)
        if not tenant:
            raise NotFoundError(f"Тенант #{tenant_id} не найден")
        tenant.is_blocked = blocked
        return tenant

    def update_tenant_tariff(self, tenant_id: int, payload: TenantTariffUpdateRequest) -> Tenant:
        tenant = self.uow.tenants.get_by_id(tenant_id)
        if not tenant:
            raise NotFoundError(f"Тенант #{tenant_id} не найден")
        tenant.daily_subscription = payload.daily_subscription
        tenant.connected_cars_count = payload.connected_cars_count
        tenant.automation_scenarios_count = payload.automation_scenarios_count
        tenant.connected_sensors_count = payload.connected_sensors_count
        return tenant

    def calculate_tenant_tariff(self, tenant_id: int) -> TariffBreakdown:
        tenant = self.uow.tenants.get_by_id(tenant_id)
        if not tenant:
            raise NotFoundError(f"Тенант #{tenant_id} не найден")
        return self.tariff_strategy.calculate(
            daily_subscription=tenant.daily_subscription,
            cars_count=tenant.connected_cars_count,
            scenarios_count=tenant.automation_scenarios_count,
            sensors_count=tenant.connected_sensors_count,
        )

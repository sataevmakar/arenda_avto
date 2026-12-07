from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.models import (
    Booking,
    Car,
    Notification,
    Payment,
    PhotoRecord,
    Tenant,
    User,
)


class TenantRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, tenant_id: int) -> Tenant | None:
        return self.session.get(Tenant, tenant_id)

    def get_by_name(self, name: str) -> Tenant | None:
        return self.session.scalar(select(Tenant).where(Tenant.name == name))

    def list_all(self) -> list[Tenant]:
        return list(self.session.scalars(select(Tenant).order_by(Tenant.id)))

    def add(self, tenant: Tenant) -> Tenant:
        self.session.add(tenant)
        self.session.flush()
        return tenant

    def delete(self, tenant: Tenant) -> None:
        self.session.delete(tenant)


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        return self.session.scalar(select(User).where(User.username == username))

    def list_all(self) -> list[User]:
        return list(self.session.scalars(select(User).order_by(User.id)))

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.flush()
        return user

    def delete(self, user: User) -> None:
        self.session.delete(user)


class CarRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, car_id: int) -> Car | None:
        return self.session.get(Car, car_id)

    def get_by_plate(self, plate_number: str) -> Car | None:
        return self.session.scalar(select(Car).where(Car.plate_number == plate_number))

    def list_all(self) -> list[Car]:
        return list(self.session.scalars(select(Car).order_by(Car.id)))

    def add(self, car: Car) -> Car:
        self.session.add(car)
        self.session.flush()
        return car

    def delete(self, car: Car) -> None:
        self.session.delete(car)


class BookingRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, booking_id: int) -> Booking | None:
        return self.session.get(Booking, booking_id)

    def list_all(self) -> list[Booking]:
        return list(self.session.scalars(select(Booking).order_by(Booking.id.desc())))

    def list_by_user(self, user_id: int) -> list[Booking]:
        return list(
            self.session.scalars(
                select(Booking).where(Booking.user_id == user_id).order_by(Booking.id.desc())
            )
        )

    def add(self, booking: Booking) -> Booking:
        self.session.add(booking)
        self.session.flush()
        return booking


class PaymentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, payment_id: int) -> Payment | None:
        return self.session.get(Payment, payment_id)

    def list_all(self) -> list[Payment]:
        return list(self.session.scalars(select(Payment).order_by(Payment.id.desc())))

    def add(self, payment: Payment) -> Payment:
        self.session.add(payment)
        self.session.flush()
        return payment

    def delete(self, payment: Payment) -> None:
        self.session.delete(payment)


class PhotoRecordRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, photo_id: int) -> PhotoRecord | None:
        return self.session.get(PhotoRecord, photo_id)

    def list_all(self) -> list[PhotoRecord]:
        return list(self.session.scalars(select(PhotoRecord).order_by(PhotoRecord.id.desc())))

    def add(self, photo: PhotoRecord) -> PhotoRecord:
        self.session.add(photo)
        self.session.flush()
        return photo


class NotificationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_by_user(self, user_id: int) -> list[Notification]:
        return list(
            self.session.scalars(
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(Notification.id.desc())
            )
        )

    def list_recent(self, limit: int = 20) -> list[Notification]:
        return list(
            self.session.scalars(select(Notification).order_by(Notification.id.desc()).limit(limit))
        )

    def add(self, notification: Notification) -> Notification:
        self.session.add(notification)
        self.session.flush()
        return notification

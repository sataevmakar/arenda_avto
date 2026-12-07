from sqlalchemy.orm import Session

from src.repositories.repositories import (
    BookingRepository,
    CarRepository,
    NotificationRepository,
    PaymentRepository,
    PhotoRecordRepository,
    TenantRepository,
    UserRepository,
)


class UnitOfWork:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.tenants = TenantRepository(session)
        self.users = UserRepository(session)
        self.cars = CarRepository(session)
        self.bookings = BookingRepository(session)
        self.payments = PaymentRepository(session)
        self.photos = PhotoRecordRepository(session)
        self.notifications = NotificationRepository(session)

    def __enter__(self) -> "UnitOfWork":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None:
            self.rollback()
        else:
            self.commit()

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()

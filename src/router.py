from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from src.config import get_resource_dir, get_settings
from src.database import get_session
from src.dtos.requests import (
    BookingCreateRequest,
    CarCreateRequest,
    CarStatusUpdateRequest,
    DebtControlRequest,
    LoginRequest,
    PaymentCreateRequest,
    RentalServiceToggleRequest,
    TenantCreateRequest,
    TenantTariffUpdateRequest,
    UserCreateRequest,
    UserProfileUpdateRequest,
)
from src.dtos.responses import (
    AuthResponse,
    BookingResponse,
    CarResponse,
    NotificationResponse,
    PaymentResponse,
    PhotoRecordResponse,
    SystemStatusResponse,
    TariffCalculationResponse,
    TenantResponse,
    UserResponse,
)
from src.services.services import (
    AuthAndUserService,
    FleetAndBookingService,
    PaymentAndTenantService,
)
from src.uow import UnitOfWork

templates_dir = get_resource_dir() / "src" / "templates"
templates = Jinja2Templates(directory=str(templates_dir))

ui_router = APIRouter(tags=["Web UI"])
auth_router = APIRouter(prefix="/api/auth", tags=["Auth & Users"])
fleet_router = APIRouter(prefix="/api/fleet", tags=["Fleet & Bookings"])
payments_router = APIRouter(prefix="/api/payments", tags=["Payments"])
tenants_router = APIRouter(prefix="/api/tenants", tags=["Tenants & Tariffs"])
system_router = APIRouter(prefix="/api/system", tags=["System"])


def get_uow(session: Session = Depends(get_session)) -> UnitOfWork:
    return UnitOfWork(session)


@ui_router.get("/", response_class=HTMLResponse, summary="Рабочий стол клиента")
def client_dashboard(request: Request, uow: UnitOfWork = Depends(get_uow)) -> HTMLResponse:
    with uow:
        users = uow.users.list_all()
        client_user = next((u for u in users if u.role == "client"), users[0] if users else None)
        cars = uow.cars.list_all()
        bookings = uow.bookings.list_all()
        payments = uow.payments.list_all()
        photos = uow.photos.list_all()
        notifications = (
            uow.notifications.list_by_user(client_user.id) if client_user else []
        )
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "user": client_user,
            "cars": cars,
            "bookings": bookings,
            "payments": payments,
            "photos": photos,
            "notifications": notifications,
        },
    )


@ui_router.get("/admin", response_class=HTMLResponse, summary="Панель администратора")
def admin_dashboard(request: Request, uow: UnitOfWork = Depends(get_uow)) -> HTMLResponse:
    with uow:
        tenants = uow.tenants.list_all()
        users = uow.users.list_all()
        cars = uow.cars.list_all()
        bookings = uow.bookings.list_all()
        payments = uow.payments.list_all()
        notifications = uow.notifications.list_recent(20)
        service = PaymentAndTenantService(uow)
        tariffs = {
            t.id: service.calculate_tenant_tariff(t.id) for t in tenants
        }
    return templates.TemplateResponse(
        "admin.html",
        {
            "request": request,
            "tenants": tenants,
            "users": users,
            "cars": cars,
            "bookings": bookings,
            "payments": payments,
            "notifications": notifications,
            "tariffs": tariffs,
            "env_mode": get_settings().env_mode,
        },
    )


@auth_router.post("/login", response_model=AuthResponse, summary="Авторизация по логину и паролю")
def login(payload: LoginRequest, uow: UnitOfWork = Depends(get_uow)) -> AuthResponse:
    with uow:
        user = AuthAndUserService(uow).authenticate(payload)
        return AuthResponse(
            authenticated=True,
            user_id=user.id,
            username=user.username,
            role=user.role,
            email=user.email,
            phone=user.phone,
            tenant_id=user.tenant_id,
        )


@auth_router.get("/users", response_model=list[UserResponse], summary="Список пользователей")
def list_users(uow: UnitOfWork = Depends(get_uow)) -> list[UserResponse]:
    with uow:
        return [UserResponse.model_validate(u) for u in uow.users.list_all()]


@auth_router.post("/users", response_model=UserResponse, status_code=201, summary="Создание профиля клиента")
def create_user(payload: UserCreateRequest, uow: UnitOfWork = Depends(get_uow)) -> UserResponse:
    with uow:
        user = AuthAndUserService(uow).create_user(payload)
        return UserResponse.model_validate(user)


@auth_router.delete("/users/{user_id}", summary="Удаление профиля клиента")
def delete_user(user_id: int, uow: UnitOfWork = Depends(get_uow)) -> dict[str, str]:
    with uow:
        AuthAndUserService(uow).delete_user(user_id)
        return {"status": "deleted", "user_id": str(user_id)}


@auth_router.patch("/users/{user_id}/profile", response_model=UserResponse, summary="Обновление e-mail и телефона")
def update_user_profile(
    user_id: int, payload: UserProfileUpdateRequest, uow: UnitOfWork = Depends(get_uow)
) -> UserResponse:
    with uow:
        user = AuthAndUserService(uow).update_profile(user_id, payload)
        return UserResponse.model_validate(user)


@auth_router.post("/users/{user_id}/block", response_model=UserResponse, summary="Блокировка профиля клиента")
def block_user(user_id: int, uow: UnitOfWork = Depends(get_uow)) -> UserResponse:
    with uow:
        return UserResponse.model_validate(AuthAndUserService(uow).toggle_block(user_id, True))


@auth_router.post("/users/{user_id}/unblock", response_model=UserResponse, summary="Разблокировка профиля клиента")
def unblock_user(user_id: int, uow: UnitOfWork = Depends(get_uow)) -> UserResponse:
    with uow:
        return UserResponse.model_validate(AuthAndUserService(uow).toggle_block(user_id, False))


@auth_router.patch("/users/{user_id}/rental-service", response_model=UserResponse, summary="Управление услугой аренды")
def toggle_rental_service(
    user_id: int, payload: RentalServiceToggleRequest, uow: UnitOfWork = Depends(get_uow)
) -> UserResponse:
    with uow:
        user = AuthAndUserService(uow).configure_rental_service(user_id, payload)
        return UserResponse.model_validate(user)


@fleet_router.get("/cars", response_model=list[CarResponse], summary="Список автомобилей и статусов")
def list_cars(uow: UnitOfWork = Depends(get_uow)) -> list[CarResponse]:
    with uow:
        return [CarResponse.model_validate(c) for c in FleetAndBookingService(uow).list_cars()]


@fleet_router.post("/cars", response_model=CarResponse, status_code=201, summary="Добавление автомобиля")
def add_car(payload: CarCreateRequest, uow: UnitOfWork = Depends(get_uow)) -> CarResponse:
    with uow:
        return CarResponse.model_validate(FleetAndBookingService(uow).add_car(payload))


@fleet_router.delete("/cars/{car_id}", summary="Удаление автомобиля")
def delete_car(car_id: int, uow: UnitOfWork = Depends(get_uow)) -> dict[str, str]:
    with uow:
        FleetAndBookingService(uow).delete_car(car_id)
        return {"status": "deleted", "car_id": str(car_id)}


@fleet_router.patch("/cars/{car_id}/status", response_model=CarResponse, summary="Смена статуса автомобиля")
def update_car_status(
    car_id: int, payload: CarStatusUpdateRequest, uow: UnitOfWork = Depends(get_uow)
) -> CarResponse:
    with uow:
        return CarResponse.model_validate(
            FleetAndBookingService(uow).change_car_status(car_id, payload.status)
        )


@fleet_router.get("/bookings", response_model=list[BookingResponse], summary="Список бронирований")
def list_bookings(uow: UnitOfWork = Depends(get_uow)) -> list[BookingResponse]:
    with uow:
        return [BookingResponse.model_validate(b) for b in uow.bookings.list_all()]


@fleet_router.post("/bookings", response_model=BookingResponse, status_code=201, summary="Создание брони")
def create_booking(payload: BookingCreateRequest, uow: UnitOfWork = Depends(get_uow)) -> BookingResponse:
    with uow:
        return BookingResponse.model_validate(FleetAndBookingService(uow).create_booking(payload))


@fleet_router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse, summary="Отмена бронирования")
def cancel_booking(booking_id: int, uow: UnitOfWork = Depends(get_uow)) -> BookingResponse:
    with uow:
        return BookingResponse.model_validate(FleetAndBookingService(uow).cancel_booking(booking_id))


@fleet_router.post("/bookings/{booking_id}/handover", response_model=BookingResponse, summary="Выдача автомобиля")
def handover_booking(booking_id: int, uow: UnitOfWork = Depends(get_uow)) -> BookingResponse:
    with uow:
        return BookingResponse.model_validate(FleetAndBookingService(uow).handover_car(booking_id))


@fleet_router.post("/bookings/{booking_id}/return", response_model=BookingResponse, summary="Возврат автомобиля")
def return_booking(
    booking_id: int, extra_fee: float = 0.0, uow: UnitOfWork = Depends(get_uow)
) -> BookingResponse:
    with uow:
        return BookingResponse.model_validate(
            FleetAndBookingService(uow).return_car(booking_id, extra_fee=extra_fee)
        )


@fleet_router.post("/photos", response_model=PhotoRecordResponse, status_code=201, summary="Загрузка фотофиксации")
async def upload_photo(
    user_id: int = Form(...),
    car_id: int = Form(...),
    stage: str = Form(...),
    notes: str = Form(""),
    file: UploadFile = File(...),
    uow: UnitOfWork = Depends(get_uow),
) -> PhotoRecordResponse:
    content = await file.read()
    with uow:
        record = FleetAndBookingService(uow).save_photo(
            user_id=user_id,
            car_id=car_id,
            stage=stage,
            filename=file.filename or "photo.jpg",
            content=content,
            notes=notes,
        )
        return PhotoRecordResponse.model_validate(record)


@fleet_router.get("/photos", response_model=list[PhotoRecordResponse], summary="Список фотоматериалов")
def list_photos(uow: UnitOfWork = Depends(get_uow)) -> list[PhotoRecordResponse]:
    with uow:
        return [PhotoRecordResponse.model_validate(p) for p in uow.photos.list_all()]


@fleet_router.get("/photos/{photo_id}/download", summary="Выгрузка фотографии")
def download_photo(photo_id: int, uow: UnitOfWork = Depends(get_uow)) -> FileResponse:
    with uow:
        record, path = FleetAndBookingService(uow).get_photo_path(photo_id)
        return FileResponse(path=path, filename=record.filename)


@fleet_router.post("/users/{user_id}/debt", response_model=UserResponse, summary="Контроль задолженностей")
def control_debt(
    user_id: int, payload: DebtControlRequest, uow: UnitOfWork = Depends(get_uow)
) -> UserResponse:
    with uow:
        return UserResponse.model_validate(FleetAndBookingService(uow).manage_debt(user_id, payload))


@payments_router.get("", response_model=list[PaymentResponse], summary="Список платежей")
def list_payments(uow: UnitOfWork = Depends(get_uow)) -> list[PaymentResponse]:
    with uow:
        return [PaymentResponse.model_validate(p) for p in uow.payments.list_all()]


@payments_router.get("/{payment_id}", response_model=PaymentResponse, summary="Статус платежа")
def get_payment(payment_id: int, uow: UnitOfWork = Depends(get_uow)) -> PaymentResponse:
    with uow:
        payment = uow.payments.get_by_id(payment_id)
        if not payment:
            from src.exceptions import NotFoundError
            raise NotFoundError(f"Платёж #{payment_id} не найден")
        return PaymentResponse.model_validate(payment)


@payments_router.post("", response_model=PaymentResponse, status_code=201, summary="Создание платежа")
def create_payment(payload: PaymentCreateRequest, uow: UnitOfWork = Depends(get_uow)) -> PaymentResponse:
    with uow:
        return PaymentResponse.model_validate(PaymentAndTenantService(uow).create_payment(payload))


@payments_router.post("/{payment_id}/confirm", response_model=PaymentResponse, summary="Подтверждение платежа")
def confirm_payment(payment_id: int, uow: UnitOfWork = Depends(get_uow)) -> PaymentResponse:
    with uow:
        return PaymentResponse.model_validate(PaymentAndTenantService(uow).confirm_payment(payment_id))


@payments_router.post("/{payment_id}/cancel", response_model=PaymentResponse, summary="Отмена платежа")
def cancel_payment(payment_id: int, uow: UnitOfWork = Depends(get_uow)) -> PaymentResponse:
    with uow:
        return PaymentResponse.model_validate(PaymentAndTenantService(uow).cancel_payment(payment_id))


@payments_router.delete("/{payment_id}", summary="Удаление платежа")
def delete_payment(payment_id: int, uow: UnitOfWork = Depends(get_uow)) -> dict[str, str]:
    with uow:
        PaymentAndTenantService(uow).delete_payment(payment_id)
        return {"status": "deleted", "payment_id": str(payment_id)}


@tenants_router.get("", response_model=list[TenantResponse], summary="Список тенантов")
def list_tenants(uow: UnitOfWork = Depends(get_uow)) -> list[TenantResponse]:
    with uow:
        return [TenantResponse.model_validate(t) for t in uow.tenants.list_all()]


@tenants_router.get("/{tenant_id}", response_model=TenantResponse, summary="Информация о тенанте")
def get_tenant(tenant_id: int, uow: UnitOfWork = Depends(get_uow)) -> TenantResponse:
    with uow:
        tenant = uow.tenants.get_by_id(tenant_id)
        if not tenant:
            from src.exceptions import NotFoundError
            raise NotFoundError(f"Тенант #{tenant_id} не найден")
        return TenantResponse.model_validate(tenant)


@tenants_router.post("", response_model=TenantResponse, status_code=201, summary="Создание тенанта")
def create_tenant(payload: TenantCreateRequest, uow: UnitOfWork = Depends(get_uow)) -> TenantResponse:
    with uow:
        return TenantResponse.model_validate(PaymentAndTenantService(uow).create_tenant(payload))


@tenants_router.delete("/{tenant_id}", summary="Удаление тенанта")
def delete_tenant(tenant_id: int, uow: UnitOfWork = Depends(get_uow)) -> dict[str, str]:
    with uow:
        PaymentAndTenantService(uow).delete_tenant(tenant_id)
        return {"status": "deleted", "tenant_id": str(tenant_id)}


@tenants_router.post("/{tenant_id}/block", response_model=TenantResponse, summary="Блокировка тенанта")
def block_tenant(tenant_id: int, uow: UnitOfWork = Depends(get_uow)) -> TenantResponse:
    with uow:
        return TenantResponse.model_validate(PaymentAndTenantService(uow).set_tenant_block(tenant_id, True))


@tenants_router.post("/{tenant_id}/unblock", response_model=TenantResponse, summary="Разблокировка тенанта")
def unblock_tenant(tenant_id: int, uow: UnitOfWork = Depends(get_uow)) -> TenantResponse:
    with uow:
        return TenantResponse.model_validate(PaymentAndTenantService(uow).set_tenant_block(tenant_id, False))


@tenants_router.put("/{tenant_id}/tariff", response_model=TenantResponse, summary="Обновление тарифа")
def update_tenant_tariff(
    tenant_id: int, payload: TenantTariffUpdateRequest, uow: UnitOfWork = Depends(get_uow)
) -> TenantResponse:
    with uow:
        return TenantResponse.model_validate(
            PaymentAndTenantService(uow).update_tenant_tariff(tenant_id, payload)
        )


@tenants_router.get("/{tenant_id}/tariff/calculate", response_model=TariffCalculationResponse, summary="Расчёт тарифа")
def calculate_tariff(tenant_id: int, uow: UnitOfWork = Depends(get_uow)) -> TariffCalculationResponse:
    with uow:
        service = PaymentAndTenantService(uow)
        tenant = uow.tenants.get_by_id(tenant_id)
        if not tenant:
            from src.exceptions import NotFoundError
            raise NotFoundError(f"Тенант #{tenant_id} не найден")
        breakdown = service.calculate_tenant_tariff(tenant_id)
        return TariffCalculationResponse(
            tenant_id=tenant.id,
            tenant_name=tenant.name,
            daily_subscription=breakdown.daily_subscription,
            cars_cost=breakdown.cars_cost,
            scenarios_cost=breakdown.scenarios_cost,
            sensors_cost=breakdown.sensors_cost,
            total_daily_cost=breakdown.total_daily_cost,
        )


@system_router.get("/status", response_model=SystemStatusResponse, summary="Состояние системы")
def system_status(uow: UnitOfWork = Depends(get_uow)) -> SystemStatusResponse:
    with uow:
        cars = uow.cars.list_all()
        users = uow.users.list_all()
        bookings = uow.bookings.list_all()
        payments = uow.payments.list_all()
        tenants = uow.tenants.list_all()
        return SystemStatusResponse(
            service_name=get_settings().app_name,
            status="operational",
            tenants_total=len(tenants),
            cars_total=len(cars),
            cars_free=sum(1 for c in cars if c.status == "свободен"),
            cars_reserved=sum(1 for c in cars if c.status == "забронирован"),
            cars_in_rent=sum(1 for c in cars if c.status == "в аренде"),
            active_bookings=sum(1 for b in bookings if b.status in {"confirmed", "active"}),
            payments_total=len(payments),
            total_debts=round(sum(u.debt_amount for u in users), 2),
        )


@system_router.get("/notifications/{user_id}", response_model=list[NotificationResponse], summary="Уведомления")
def get_user_notifications(user_id: int, uow: UnitOfWork = Depends(get_uow)) -> list[NotificationResponse]:
    with uow:
        return [
            NotificationResponse.model_validate(n)
            for n in uow.notifications.list_by_user(user_id)
        ]


@ui_router.post("/ui/book")
def ui_book(
    user_id: int = Form(...),
    car_id: int = Form(...),
    hours: int = Form(...),
    prepayment_amount: float = Form(...),
    uow: UnitOfWork = Depends(get_uow),
) -> RedirectResponse:
    with uow:
        FleetAndBookingService(uow).create_booking(
            BookingCreateRequest(
                user_id=user_id,
                car_id=car_id,
                hours=hours,
                prepayment_amount=prepayment_amount,
            )
        )
    return RedirectResponse(url="/", status_code=303)


@ui_router.post("/ui/profile")
def ui_profile(
    user_id: int = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    uow: UnitOfWork = Depends(get_uow),
) -> RedirectResponse:
    with uow:
        AuthAndUserService(uow).update_profile(
            user_id, UserProfileUpdateRequest(email=email, phone=phone)
        )
    return RedirectResponse(url="/", status_code=303)


@ui_router.post("/ui/photo")
async def ui_photo(
    user_id: int = Form(...),
    car_id: int = Form(...),
    stage: str = Form(...),
    notes: str = Form(""),
    file: UploadFile = File(...),
    uow: UnitOfWork = Depends(get_uow),
) -> RedirectResponse:
    content = await file.read()
    with uow:
        FleetAndBookingService(uow).save_photo(
            user_id=user_id,
            car_id=car_id,
            stage=stage,
            filename=file.filename or "photo.jpg",
            content=content,
            notes=notes,
        )
    return RedirectResponse(url="/", status_code=303)

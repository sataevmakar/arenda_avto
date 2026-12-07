import threading
import time
import webbrowser
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.httpsredirect import HTTPSRedirectMiddleware

from src.config import get_settings
from src.database import SessionLocal, create_db_engine
from src.exceptions import AppError
from src.models.models import Base, Car, Notification, Tenant, User
from src.router import (
    auth_router,
    fleet_router,
    payments_router,
    system_router,
    tenants_router,
    ui_router,
)
from src.services.services import hash_password


def seed_initial_data() -> None:
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(bind=engine)
    settings.ensure_upload_path()

    with SessionLocal() as session:
        existing_tenant = session.query(Tenant).first()
        if existing_tenant:
            return

        tenant = Tenant(
            name="MetroFleet Moscow",
            daily_subscription=settings.default_daily_subscription,
            connected_cars_count=4,
            automation_scenarios_count=3,
            connected_sensors_count=8,
        )
        session.add(tenant)
        session.flush()

        admin = User(
            tenant_id=tenant.id,
            username="admin_ops",
            password_hash=hash_password("Admin123!"),
            role="admin",
            email="ops@arenda-avto.ru",
            phone="+79000000001",
        )
        client = User(
            tenant_id=tenant.id,
            username="client_demo",
            password_hash=hash_password("Client123!"),
            role="client",
            email="client@arenda-avto.ru",
            phone="+79001112233",
        )
        session.add_all([admin, client])
        session.flush()

        cars = [
            Car(tenant_id=tenant.id, model_name="Kia Rio", plate_number="К404МН77", hourly_rate=220.0, status="свободен"),
            Car(tenant_id=tenant.id, model_name="Hyundai Solaris", plate_number="М712ОР77", hourly_rate=240.0, status="свободен"),
            Car(tenant_id=tenant.id, model_name="Volkswagen Polo", plate_number="Т305АХ77", hourly_rate=260.0, status="свободен"),
            Car(tenant_id=tenant.id, model_name="Skoda Rapid", plate_number="Н819ЕК77", hourly_rate=270.0, status="свободен"),
        ]
        session.add_all(cars)
        session.add(
            Notification(
                user_id=client.id,
                message="Добро пожаловать в сервис «АрендаАвто». Доступно 4 автомобиля.",
                is_read=False,
            )
        )
        session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_initial_data()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="АрендаАвто — Система управления арендой автомобилей",
        description=(
            "REST API и веб-интерфейс для онлайн-бронирования, управления статусами автопарка, "
            "эквайринга, фотофиксации, контроля задолженностей и тарификации тенантов."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    if settings.env_mode.lower() == "https_enforced":
        app.add_middleware(HTTPSRedirectMiddleware)

    upload_path = settings.ensure_upload_path()
    app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else {}
        msg = first_error.get("msg", "Ошибка валидации входных данных")
        loc = " -> ".join(str(part) for part in first_error.get("loc", []))
        detail = f"{loc}: {msg}" if loc else msg
        return JSONResponse(status_code=422, content={"detail": detail})

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={"detail": f"Ошибка обработки запроса: {type(exc).__name__}"},
        )

    app.include_router(ui_router)
    app.include_router(auth_router)
    app.include_router(fleet_router)
    app.include_router(payments_router)
    app.include_router(tenants_router)
    app.include_router(system_router)
    return app


app = create_app()


def _open_browser_later(url: str) -> None:
    time.sleep(1.5)
    webbrowser.open(url)


if __name__ == "__main__":
    import uvicorn

    url = "http://127.0.0.1:8000/"
    threading.Thread(target=_open_browser_later, args=(url,), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)

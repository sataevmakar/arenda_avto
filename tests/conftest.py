from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config import Settings
from src.database import get_session
from src.main import create_app
from src.models.models import Base, Car, Tenant, User
from src.services.services import hash_password


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_arenda.db"
    uploads = tmp_path / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    return Settings(
        app_name="arenda_avto_test",
        env_mode="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        upload_dir=str(uploads),
        default_daily_subscription=500.0,
        car_daily_rate=300.0,
        scenario_daily_rate=50.0,
        sensor_daily_rate=20.0,
    )


@pytest.fixture()
def client(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    engine = create_engine(
        test_settings.database_url,
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as session:
        tenant = Tenant(
            name="TestFleet",
            daily_subscription=500.0,
            connected_cars_count=2,
            automation_scenarios_count=2,
            connected_sensors_count=5,
        )
        session.add(tenant)
        session.flush()
        client_user = User(
            tenant_id=tenant.id,
            username="driver1",
            password_hash=hash_password("Pass123!"),
            role="client",
            email="driver1@test.ru",
            phone="+79005550001",
        )
        session.add(client_user)
        session.add(
            Car(
                tenant_id=tenant.id,
                model_name="Toyota Corolla",
                plate_number="Е777КХ77",
                hourly_rate=300.0,
                status="свободен",
            )
        )
        session.commit()

    def override_get_session():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr("src.router.get_settings", lambda: test_settings)
    monkeypatch.setattr("src.main.get_settings", lambda: test_settings)
    monkeypatch.setattr("src.main.seed_initial_data", lambda: None)

    app = create_app()
    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()

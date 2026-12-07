# Архитектура системы arenda_avto

- Слои: `router.py` (FastAPI + Jinja2) -> `services/services.py` (бизнес-логика) -> `uow.py` (Unit of Work) -> `repositories/repositories.py` -> `models/models.py` (SQLAlchemy 2.0).
- Паттерны GoF: `Strategy` (`CreditResourceTariffStrategy`), `Factory` (`FactoryRegistry`), `State` (`CarStatusTransitionPolicy`), `Observer` (`WebNotificationObserver`).

class AppError(Exception):
    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class NotFoundError(AppError):
    def __init__(self, detail: str = "Запрашиваемый объект не найден") -> None:
        super().__init__(detail=detail, status_code=404)


class ConflictError(AppError):
    def __init__(self, detail: str = "Конфликт состояния операции") -> None:
        super().__init__(detail=detail, status_code=409)


class ValidationDomainError(AppError):
    def __init__(self, detail: str = "Некорректные данные запроса") -> None:
        super().__init__(detail=detail, status_code=400)

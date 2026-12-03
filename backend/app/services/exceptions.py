class AppError(Exception):
    """Base application exception mapped to clean HTTP error responses."""

    def __init__(self, detail: str, status_code: int = 400, code: str = "BAD_REQUEST") -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.code = code


class UnauthorizedError(AppError):
    def __init__(self, detail: str = "Authentication required.", code: str = "UNAUTHORIZED") -> None:
        super().__init__(detail=detail, status_code=401, code=code)


class ForbiddenError(AppError):
    def __init__(self, detail: str = "You do not have permission to perform this action.", code: str = "FORBIDDEN") -> None:
        super().__init__(detail=detail, status_code=403, code=code)


class NotFoundError(AppError):
    def __init__(self, detail: str = "Resource not found.", code: str = "NOT_FOUND") -> None:
        super().__init__(detail=detail, status_code=404, code=code)


class ConflictError(AppError):
    def __init__(self, detail: str = "Resource conflict.", code: str = "CONFLICT") -> None:
        super().__init__(detail=detail, status_code=409, code=code)


class ValidationAppError(AppError):
    def __init__(self, detail: str = "Invalid request input.", code: str = "VALIDATION_ERROR") -> None:
        super().__init__(detail=detail, status_code=400, code=code)


class IntegrityAppError(AppError):
    def __init__(
        self,
        detail: str = "Document integrity verification failed.",
        code: str = "INTEGRITY_ERROR",
    ) -> None:
        super().__init__(detail=detail, status_code=422, code=code)

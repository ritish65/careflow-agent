from typing import Any


class AppError(Exception):
    def __init__(
        self, status_code: int, code: str, message: str, details: dict[str, Any] | None = None
    ):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, resource: str, resource_id: str):
        super().__init__(
            404, "not_found", f"{resource} not found", {"resource": resource, "id": resource_id}
        )


class ForbiddenError(AppError):
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(403, "forbidden", message)


class ConflictError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(409, "conflict", message, details)


class ValidationError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(422, "validation_error", message, details)


class ApprovalRequiredError(AppError):
    def __init__(self, action: str):
        super().__init__(
            409, "approval_required", f"Human approval is required for {action}", {"action": action}
        )

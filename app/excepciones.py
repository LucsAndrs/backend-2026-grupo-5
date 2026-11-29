class ApiError(Exception):
    def __init__(self, message: str, details: list[str] | None = None):
        self.message = message
        self.details = details or []
        super().__init__(message)


class ResourceNotFoundError(ApiError):
    code = "RESOURCE_NOT_FOUND"
    status_code = 404


class ConflictError(ApiError):
    code = "CONFLICT"
    status_code = 409


class BusinessRuleError(ApiError):
    code = "BUSINESS_RULE_VIOLATION"
    status_code = 400


class InternalError(ApiError):
    code = "INTERNAL_ERROR"
    status_code = 500


class UnauthorizedError(ApiError):
    code = "UNAUTHORIZED"
    status_code = 401


class ForbiddenError(ApiError):
    code = "FORBIDDEN"
    status_code = 403

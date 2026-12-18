"""
Domain exceptions raised by the service layer.

Services stay independent of HTTP: they raise these, and a single exception
handler in main.py turns them into JSON responses with the right status code:
    {"detail": "<human readable message>", "code": "<machine readable code>"}
"""


class AppError(Exception):
    status_code: int = 400
    error_code: str = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AuthenticationError(AppError):
    status_code = 401
    error_code = "not_authenticated"


class PermissionDeniedError(AppError):
    status_code = 403
    error_code = "permission_denied"


class NotFoundError(AppError):
    status_code = 404
    error_code = "not_found"


class ConflictError(AppError):
    """The request is valid but clashes with current state (sold out, already paid...)."""

    status_code = 409
    error_code = "conflict"


class BusinessRuleError(AppError):
    """The request breaks a business rule (e.g. refund window closed)."""

    status_code = 400
    error_code = "business_rule_violation"


class PaymentFailedError(AppError):
    status_code = 402
    error_code = "payment_failed"

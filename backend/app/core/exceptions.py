from fastapi import HTTPException, status


class OmniStudioError(Exception):
    """Base domain exception."""

    def __init__(self, message: str, code: str = "domain_error", http_status: int = 400):
        self.message = message
        self.code = code
        self.http_status = http_status
        super().__init__(message)


class TenantIsolationError(OmniStudioError):
    def __init__(self, message: str = "Cross-tenant access denied"):
        super().__init__(message, code="tenant_isolation_violation", http_status=status.HTTP_403_FORBIDDEN)


class QuotaExceededError(OmniStudioError):
    def __init__(self, message: str, code: str = "quota_exceeded"):
        super().__init__(message, code=code, http_status=status.HTTP_402_PAYMENT_REQUIRED)


class ProviderConfigurationError(OmniStudioError):
    """Raised when an external paid API key, OAuth app credential, or capability is missing/unsupported."""

    def __init__(self, provider: str, message: str, action_required: str = ""):
        self.provider = provider
        self.action_required = action_required
        detail = f"[{provider}] {message}"
        if action_required:
            detail += f" Action required: {action_required}"
        super().__init__(detail, code="provider_not_configured", http_status=status.HTTP_424_FAILED_DEPENDENCY)


class ProviderCapabilityError(OmniStudioError):
    """Raised when a requested format/duration/aspect ratio is unsupported by the selected provider."""

    def __init__(self, provider: str, message: str):
        super().__init__(
            f"[{provider}] Capability validation failed: {message}",
            code="provider_capability_unsupported",
            http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )


class ApprovalRequiredError(OmniStudioError):
    def __init__(self, message: str = "Content cannot be published without explicit authorized human approval"):
        super().__init__(message, code="approval_required", http_status=status.HTTP_409_CONFLICT)


def to_http_exception(exc: OmniStudioError) -> HTTPException:
    return HTTPException(
        status_code=exc.http_status,
        detail={"code": exc.code, "message": exc.message},
    )

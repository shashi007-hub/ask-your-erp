"""Domain errors. Each carries a stable `code`; api/errors.py maps codes to HTTP."""


class DomainError(Exception):
    code = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UnauthenticatedError(DomainError):
    code = "unauthenticated"


class CsrfFailedError(DomainError):
    code = "csrf_failed"


class NotFoundError(DomainError):
    code = "not_found"


class RateLimitedError(DomainError):
    code = "rate_limited"


class BudgetExceededError(DomainError):
    code = "budget_exceeded"


class IndexNotReadyError(DomainError):
    code = "index_not_ready"


class UnsafeSqlError(DomainError):
    code = "unsafe_sql"


class LlmUnavailableError(DomainError):
    code = "llm_unavailable"


class LlmTransientError(LlmUnavailableError):
    """Rate limited / overloaded / network blip: worth retrying."""


class QueryTimeoutError(DomainError):
    code = "query_timeout"


class SqlExecutionError(DomainError):
    """The database rejected a validated query (unknown column, type error...). Worth a retry."""

    code = "sql_error"


class PromptTooLargeError(DomainError):
    """The retrieved schema does not fit the configured prompt budget."""

    code = "prompt_too_large"


class IndexJobRunningError(DomainError):
    code = "index_job_running"


class ForbiddenError(DomainError):
    code = "forbidden"

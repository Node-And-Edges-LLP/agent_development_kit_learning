"""SDK exceptions. (S2-M1)"""


class AgentKitError(Exception):
    """Base class for all agentkit errors."""


class LLMError(AgentKitError):
    """An LLM request failed. ``status`` is the HTTP status (None for network errors)."""

    def __init__(self, message: str, status: int | None = None, body: str | None = None):
        super().__init__(message)
        self.status = status
        self.body = body


class ToolValidationError(AgentKitError):
    """Arguments did not match the tool's schema."""

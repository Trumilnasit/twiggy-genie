class RuleError(Exception):
    """Business-rule failure with a stable code; services raise it, API and MCP layers map it."""

    def __init__(self, code: str, message: str, details: dict | None = None, hint: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        self.hint = hint

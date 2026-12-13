class LocalMCPError(Exception):
    """An error safe to return to the MCP caller."""

    code = "localmcp_error"

    def __init__(self, message: str, *, details: object = None):
        super().__init__(message)
        self.message = message
        self.details = details

    def as_dict(self) -> dict:
        result = {"code": self.code, "message": self.message}
        if self.details is not None:
            result["details"] = self.details
        return result


class AuthenticationError(LocalMCPError):
    code = "authentication_failed"


class OfflineError(LocalMCPError):
    code = "computer_offline"


class RequestTimeout(LocalMCPError):
    code = "request_timeout"


class ToolError(LocalMCPError):
    code = "tool_error"

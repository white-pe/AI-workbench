class AppError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "资源不存在") -> None:
        super().__init__(message, status_code=404)


class ConflictError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=409)


class UnsupportedMediaError(AppError):
    def __init__(self, message: str = "暂不支持该文件类型预览") -> None:
        super().__init__(message, status_code=415)


class AgentInvocationError(AppError):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message, status_code=status_code)


class WorkflowCancelledError(Exception):
    """Raised when the user requests cancellation of an in-flight agent execution."""

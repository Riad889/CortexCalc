class ToolError(Exception):
    """Base exception for tool registry and execution failures."""


class UnknownToolError(ToolError):
    pass


class InvalidToolArgumentsError(ToolError):
    pass


class ToolExecutionError(ToolError):
    pass


class DivisionByZeroError(ToolExecutionError):
    pass


class LLMError(Exception):
    """Base exception for language model client failures."""


class LLMConfigurationError(LLMError):
    pass


class LLMRequestError(LLMError):
    pass


class LLMTimeoutError(LLMRequestError):
    pass


class LLMResponseError(LLMError):
    pass


class AgentError(Exception):
    """Base exception for orchestration failures."""


class AgentProtocolError(AgentError):
    pass


class ContextWindowExceeded(AgentError):
    def __init__(self, required_tokens: int, available_tokens: int) -> None:
        super().__init__(
            f"Context requires {required_tokens} tokens; "
            f"the available input budget is {available_tokens}."
        )
        self.required_tokens = required_tokens
        self.available_tokens = available_tokens

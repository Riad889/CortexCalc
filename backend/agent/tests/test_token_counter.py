import pytest

from agent.token_counter import TokenCounter, TokenCounterConfigurationError


def test_context_count_includes_message_and_tool_payloads() -> None:
    counter = TokenCounter()
    context_tokens = counter.count_context(
        [{"role": "user", "content": "calculate 2 + 2"}],
        [{"type": "function", "function": {"name": "add"}}],
    )

    assert context_tokens > counter.count_text("calculate 2 + 2")


def test_unknown_encoding_is_reported() -> None:
    with pytest.raises(TokenCounterConfigurationError):
        TokenCounter("not-a-real-encoding")

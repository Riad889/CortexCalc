import json
from collections.abc import Mapping, Sequence

import tiktoken


class TokenCounterConfigurationError(ValueError):
    pass


class TokenCounter:
    def __init__(self, encoding_name: str = "cl100k_base") -> None:
        try:
            self._encoding = tiktoken.get_encoding(encoding_name)
        except ValueError as exc:
            raise TokenCounterConfigurationError(
                f"Unknown tiktoken encoding: {encoding_name}"
            ) from exc

    def count_text(self, text: str) -> int:
        return len(self._encoding.encode(text, disallowed_special=()))

    def count_context(
        self,
        messages: Sequence[Mapping[str, object]],
        tools: Sequence[Mapping[str, object]],
    ) -> int:
        serialized_context = json.dumps(
            {"messages": list(messages), "tools": list(tools)},
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        return self.count_text(serialized_context)

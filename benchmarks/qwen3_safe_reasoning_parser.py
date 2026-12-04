"""Qwen3/Qwen3.5 reasoning parser with <tool_call> fallback when </think> is omitted.

Behaves identically to vLLM's built-in `qwen3` reasoning parser whenever `</think>`
is present. If thinking is enabled and the model omits `</think>` before emitting
`<tool_call>`, treats `<tool_call>` as an implicit reasoning boundary so the tool
call reaches `content` and is handed off cleanly to `--tool-call-parser qwen3_coder`
in BOTH non-streaming and streaming (e.g. OpenCode) modes.

Usage:
    vllm serve ... \
      --enable-auto-tool-choice \
      --tool-call-parser qwen3_coder \
      --reasoning-parser-plugin benchmarks/qwen3_safe_reasoning_parser.py \
      --reasoning-parser qwen3_safe
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING

from vllm.entrypoints.openai.engine.protocol import DeltaMessage
from vllm.reasoning.abs_reasoning_parsers import ReasoningParserManager
from vllm.reasoning.qwen3_reasoning_parser import Qwen3ReasoningParser

if TYPE_CHECKING:
    from vllm.entrypoints.openai.chat_completion.protocol import ChatCompletionRequest
    from vllm.entrypoints.openai.responses.protocol import ResponsesRequest
    from vllm.tokenizers import TokenizerLike


class Qwen3SafeReasoningParser(Qwen3ReasoningParser):
    """Qwen3ReasoningParser with `<tool_call>` fallback for missing `</think>`."""

    tool_call_start: str = "<tool_call>"

    def __init__(self, tokenizer: "TokenizerLike", *args, **kwargs):
        super().__init__(tokenizer, *args, **kwargs)
        tc_id = self.vocab.get(self.tool_call_start)
        if tc_id is None and hasattr(tokenizer, "convert_tokens_to_ids"):
            cand = tokenizer.convert_tokens_to_ids(self.tool_call_start)
            if isinstance(cand, int) and cand >= 0:
                tc_id = cand
        self.tool_call_start_id: int | None = tc_id

    def is_reasoning_end(self, input_ids: Sequence[int]) -> bool:
        """Return True if reasoning ended via `</think>` OR implicit `<tool_call>`.

        Scans backwards so that on `prompt_token_ids` ending with `<think>\\n`,
        `start_token_id` is encountered before any historical `<tool_call>` and
        returns False (thinking active). On streaming `output_token_ids`, seeing
        `tool_call_start_id` triggers handoff to the streaming tool parser.
        """
        start_id = self.start_token_id
        end_id = self.end_token_id
        tc_id = self.tool_call_start_id
        for i in range(len(input_ids) - 1, -1, -1):
            tok = input_ids[i]
            if tok == start_id:
                return False
            if tok == end_id or (tc_id is not None and tok == tc_id):
                return True
        return False

    def is_reasoning_end_streaming(
        self, input_ids: Sequence[int], delta_ids: Iterable[int]
    ) -> bool:
        end_id = self.end_token_id
        tc_id = self.tool_call_start_id
        for tok in delta_ids:
            if tok == end_id or (tc_id is not None and tok == tc_id):
                return True
        return False

    def extract_content_ids(self, input_ids: list[int]) -> list[int]:
        """Extract token IDs belonging to content after reasoning ends.

        When transitioning via `</think>`, drop `</think>` (standard behavior).
        When transitioning via implicit `<tool_call>`, KEEP `<tool_call>` so the
        downstream streaming tool parser receives the opening delimiter.
        """
        if self.end_token_id in input_ids:
            return input_ids[input_ids.index(self.end_token_id) + 1 :]
        if self.tool_call_start_id is not None and self.tool_call_start_id in input_ids:
            return input_ids[input_ids.index(self.tool_call_start_id) :]
        return []

    def extract_reasoning(
        self, model_output: str, request: "ChatCompletionRequest | ResponsesRequest"
    ) -> tuple[str | None, str | None]:
        # Strip optional leading <think>
        parts = model_output.partition(self.start_token)
        text = parts[2] if parts[1] else parts[0]

        if self.end_token in text:
            reasoning, _, content = text.partition(self.end_token)
            return reasoning or None, content or None

        if not self.thinking_enabled:
            return None, text or None

        # Fallback: model omitted </think> and went straight into <tool_call>
        tc_idx = text.find(self.tool_call_start)
        if tc_idx >= 0:
            reasoning = text[:tc_idx] or None
            content = text[tc_idx:] or None
            return reasoning, content

        # Genuinely truncated mid-thinking (no </think>, no <tool_call>)
        return text or None, None

    def extract_reasoning_streaming(
        self,
        previous_text: str,
        current_text: str,
        delta_text: str,
        previous_token_ids: Sequence[int],
        current_token_ids: Sequence[int],
        delta_token_ids: Sequence[int],
    ) -> DeltaMessage | None:
        if self.start_token_id in delta_token_ids:
            start_idx = delta_text.find(self.start_token)
            if start_idx >= 0:
                delta_text = delta_text[start_idx + len(self.start_token) :]

        # Normal </think> end token handling
        if self.end_token_id in delta_token_ids:
            end_idx = delta_text.find(self.end_token)
            if end_idx >= 0:
                reasoning = delta_text[:end_idx] or None
                content = delta_text[end_idx + len(self.end_token) :] or None
                if not reasoning and not content:
                    return None
                return DeltaMessage(reasoning=reasoning, content=content)
            return None

        if not delta_text:
            return None

        # Already transitioned to content (via </think> or earlier <tool_call> fallback)
        if self.end_token_id in previous_token_ids:
            return DeltaMessage(content=delta_text)
        if (
            self.tool_call_start_id is not None
            and self.tool_call_start_id in previous_token_ids
        ) or (self.tool_call_start in previous_text):
            return DeltaMessage(content=delta_text)

        # Fallback transition: <tool_call> appears in this delta without prior </think>
        tc_in_delta = (
            self.tool_call_start_id is not None
            and self.tool_call_start_id in delta_token_ids
        ) or (self.tool_call_start in delta_text)
        if tc_in_delta:
            tc_idx = delta_text.find(self.tool_call_start)
            if tc_idx >= 0:
                reasoning = delta_text[:tc_idx] or None
                content = delta_text[tc_idx:] or None
                return DeltaMessage(reasoning=reasoning, content=content)
            return DeltaMessage(content=delta_text)

        return DeltaMessage(reasoning=delta_text)


ReasoningParserManager.register_module(
    name="qwen3_safe",
    force=True,
    module=Qwen3SafeReasoningParser,
)

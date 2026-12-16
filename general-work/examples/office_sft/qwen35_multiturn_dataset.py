"""Multi-turn SFT dataset for Qwen3.5 tool-use trajectories in veRL / Uni-Agent.

Stock veRL MultiTurnSFTDataset tokenizes one message at a time, which breaks on
Qwen3.5 chat templates when a conversation starts with a `system` message and splits
parallel `tool` responses across separate user turns. This subclass renders the full
conversation once via the model chat template and masks loss onto assistant turns only.
"""

from __future__ import annotations

import json
from typing import Any

import torch
import torch.nn.functional as F

from verl.utils.dataset.dataset_utils import DatasetPadMode
from verl.utils.dataset.multiturn_sft_dataset import MultiTurnSFTDataset
from verl.utils.py_functional import convert_nested_value_to_list_recursive


def _decode_tools(raw_tools: Any) -> list[dict[str, Any]] | None:
    if raw_tools is None:
        return None
    if isinstance(raw_tools, str):
        text = raw_tools.strip()
        if not text:
            return None
        parsed = json.loads(text)
        return parsed if isinstance(parsed, list) and parsed else None
    if isinstance(raw_tools, list) and raw_tools:
        return raw_tools
    return None


def _decode_tool_arguments(raw_args: Any) -> dict[str, Any]:
    if isinstance(raw_args, dict):
        return {k: v for k, v in raw_args.items() if v is not None}
    if isinstance(raw_args, str):
        text = raw_args.strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {"raw": raw_args}
    return {}


def _clean_messages(
    raw_messages: list[dict[str, Any]],
    *,
    enable_thinking: bool,
) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for msg in raw_messages:
        role = msg.get("role")
        if not role:
            continue

        item: dict[str, Any] = {
            "role": role,
            "content": msg.get("content") or "",
        }

        if role == "assistant":
            reasoning = (msg.get("reasoning_content") or "").strip()
            if enable_thinking and reasoning:
                item["reasoning_content"] = reasoning

            raw_calls = msg.get("tool_calls") or []
            if raw_calls:
                calls: list[dict[str, Any]] = []
                for call in raw_calls:
                    fn = call.get("function") or {}
                    name = fn.get("name") or ""
                    if not name:
                        continue
                    calls.append(
                        {
                            "id": call.get("id") or "",
                            "type": call.get("type") or "function",
                            "function": {
                                "name": name,
                                "arguments": _decode_tool_arguments(fn.get("arguments")),
                            },
                        }
                    )
                if calls:
                    item["tool_calls"] = calls

        elif role == "tool":
            if msg.get("tool_call_id"):
                item["tool_call_id"] = msg["tool_call_id"]
            if msg.get("name"):
                item["name"] = msg["name"]

        cleaned.append(item)
    return cleaned


def _build_assistant_loss_mask(
    token_ids: list[int],
    *,
    assistant_header: list[int],
    think_open: list[int],
    empty_think: list[int],
    im_end_id: int,
    enable_thinking: bool,
) -> list[int]:
    n = len(token_ids)
    mask = [0] * n
    header_len = len(assistant_header)
    think_open_len = len(think_open)
    empty_think_len = len(empty_think)

    pos = 0
    while pos <= n - header_len:
        if token_ids[pos : pos + header_len] != assistant_header:
            pos += 1
            continue

        start = pos + header_len
        if not enable_thinking and empty_think_len > 0 and token_ids[start : start + empty_think_len] == empty_think:
            start += empty_think_len
        elif think_open_len > 0 and token_ids[start : start + think_open_len] == think_open:
            start += think_open_len

        end = start
        while end < n and token_ids[end] != im_end_id:
            end += 1

        stop = min(end + 1, n)
        for idx in range(start, stop):
            mask[idx] = 1
        pos = stop

    return mask


class Qwen35MultiTurnSFTDataset(MultiTurnSFTDataset):
    """Full-sequence multi-turn SFT dataset tailored for Qwen3.5 chat templates."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._assistant_header = self.tokenizer.encode("<|im_start|>assistant\n", add_special_tokens=False)
        self._think_open = self.tokenizer.encode("<think>\n", add_special_tokens=False)
        self._empty_think = self.tokenizer.encode("<think>\n\n</think>\n\n", add_special_tokens=False)
        self._im_end_id = self.tokenizer.convert_tokens_to_ids("<|im_end|>")
        self._use_mrope_4d = (
            self.processor is not None
            and hasattr(self.processor, "image_processor")
            and "Qwen2VLImageProcessor" in self.processor.image_processor.__class__.__name__
        )

    def _build_position_ids(self, seq_len: int) -> torch.Tensor:
        base = torch.arange(seq_len, dtype=torch.long)
        if self._use_mrope_4d:
            return base.unsqueeze(0).expand(4, -1).clone()
        return base

    def __getitem__(self, item: int) -> dict[str, torch.Tensor]:
        row = self.dataframe.iloc[item].to_dict()
        raw_messages = convert_nested_value_to_list_recursive(row[self.messages_key])
        raw_tools = self.tools[item] if self.tools is not None else None
        tools = _decode_tools(raw_tools)

        enable_thinking = (
            self.enable_thinking[item] if self.enable_thinking is not None else self.enable_thinking_default
        )
        enable_thinking = True if enable_thinking is None else bool(enable_thinking)

        messages = _clean_messages(raw_messages, enable_thinking=enable_thinking)
        rendered = self.tokenizer.apply_chat_template(
            messages,
            tools=tools,
            tokenize=False,
            add_generation_prompt=False,
            enable_thinking=enable_thinking,
            **self.apply_chat_template_kwargs,
        )
        token_ids = self.tokenizer.encode(rendered, add_special_tokens=False)
        loss_mask_list = _build_assistant_loss_mask(
            token_ids,
            assistant_header=self._assistant_header,
            think_open=self._think_open,
            empty_think=self._empty_think,
            im_end_id=self._im_end_id,
            enable_thinking=enable_thinking,
        )

        input_ids = torch.tensor(token_ids, dtype=torch.long)
        loss_mask = torch.tensor(loss_mask_list, dtype=torch.long)
        attention_mask = torch.ones_like(input_ids)
        position_ids = self._build_position_ids(input_ids.shape[0])

        seq_len = input_ids.shape[0]
        if seq_len > self.max_length:
            if self.truncation == "error":
                raise ValueError(f"Sequence length {seq_len} exceeds max_length={self.max_length}")
            if self.truncation == "left":
                input_ids = input_ids[-self.max_length :]
                loss_mask = loss_mask[-self.max_length :]
                attention_mask = attention_mask[-self.max_length :]
                position_ids = position_ids[..., -self.max_length :]
            else:
                input_ids = input_ids[: self.max_length]
                loss_mask = loss_mask[: self.max_length]
                attention_mask = attention_mask[: self.max_length]
                position_ids = position_ids[..., : self.max_length]
            seq_len = self.max_length

        if self.pad_mode == DatasetPadMode.NO_PADDING:
            return {
                "input_ids": input_ids,
                "position_ids": position_ids,
                "loss_mask": loss_mask,
            }

        if seq_len < self.max_length:
            pad_len = self.max_length - seq_len
            pad_token_id = self.tokenizer.pad_token_id if self.tokenizer.pad_token_id is not None else 0
            input_ids = torch.cat((input_ids, torch.full((pad_len,), pad_token_id, dtype=torch.long)))
            attention_mask = torch.cat((attention_mask, torch.zeros((pad_len,), dtype=torch.long)))
            loss_mask = torch.cat((loss_mask, torch.zeros((pad_len,), dtype=torch.long)))
            position_ids = F.pad(position_ids, (0, pad_len), value=0)

        return {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
            "position_ids": position_ids,
            "loss_mask": loss_mask,
        }

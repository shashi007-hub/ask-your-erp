"""Fallback token estimate when the provider omits `usage`: about 4 characters per token.

Rows priced from an estimate are stored with tokens_estimated = true; the UI shows "≈".
"""

import math

from erp_ask.llm.client import ChatRequest, Usage

CHARS_PER_TOKEN = 4
PER_MESSAGE_OVERHEAD = 4  # role markers and separators


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def estimate_usage(request: ChatRequest, completion: str) -> Usage:
    prompt = sum(estimate_tokens(m.content) + PER_MESSAGE_OVERHEAD for m in request.messages)
    return Usage(
        prompt_tokens=prompt, completion_tokens=estimate_tokens(completion), estimated=True
    )

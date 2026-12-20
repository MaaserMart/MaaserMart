"""Providers that speak the OpenAI Chat Completions API (D-075, D-105).

Built in: OpenAI, DeepSeek and OpenRouter.

DeepSeek's API and OpenRouter's router use the same wire format at different
addresses, so they share one class with different defaults. Another compatible
vendor is a three-line subclass. Requests go out through the standard library,
so no SDK is added.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Sequence
from typing import Any

from .base import ChatProvider, Message, ProviderError, Reply, Tool, ToolCall, Usage


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse a redirect instead of following it.

    urllib follows a 30x by default, which for a request carrying the vendor's
    bearer key would send that key wherever the response points (S6). A provider
    API has no legitimate reason to redirect a chat completion, so a redirect is
    an error here.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_open = urllib.request.build_opener(_NoRedirect)


def _wire_message(message: Message) -> dict[str, Any]:
    wire: dict[str, Any] = {"role": message.role, "content": message.content}
    if message.tool_calls:
        wire["tool_calls"] = [
            {
                "id": call.id,
                "type": "function",
                "function": {
                    "name": call.name,
                    "arguments": json.dumps(call.arguments or {}),
                },
            }
            for call in message.tool_calls
        ]
    if message.tool_call_id is not None:
        wire["tool_call_id"] = message.tool_call_id
    return wire


def _wire_tool(tool: Tool) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }


def _parse_arguments(raw: Any) -> dict[str, Any] | None:
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _parse_reply(body: dict[str, Any]) -> Reply:
    try:
        message = body["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        raise ProviderError("The response had no message.") from None
    calls = tuple(
        ToolCall(
            id=str(call.get("id", "")),
            name=str(call.get("function", {}).get("name", "")),
            arguments=_parse_arguments(call.get("function", {}).get("arguments")),
        )
        for call in message.get("tool_calls") or ()
    )
    usage = body.get("usage") or {}
    return Reply(
        text=message.get("content") or "",
        tool_calls=calls,
        usage=Usage(
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
        ),
    )


class OpenAICompatibleProvider(ChatProvider):
    """POST {base_url}/chat/completions with a bearer key."""

    base_url = ""
    extra_headers: dict[str, str] = {}

    def __init__(self, *, base_url: str = "", **kwargs):
        super().__init__(**kwargs)
        if base_url:
            self.base_url = base_url

    def _payload(self, messages: Sequence[Message], tools: Sequence[Tool]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [_wire_message(m) for m in messages],
        }
        if tools:
            payload["tools"] = [_wire_tool(t) for t in tools]
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.max_tokens is not None:
            payload["max_tokens"] = self.max_tokens
        return payload

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            **self.extra_headers,
        }

    def complete(self, messages: Sequence[Message], tools: Sequence[Tool] = ()) -> Reply:
        if not self.api_key:
            raise ProviderError(f"No API key is set for {self.name}.")
        request = urllib.request.Request(
            self.base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(self._payload(messages, tools)).encode(),
            headers=self._headers(),
            method="POST",
        )
        try:
            with _open.open(request, timeout=self.timeout) as response:  # noqa: S310
                body = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            # 429 and the vendor's own failures pass; a bad key or request will not.
            raise ProviderError(
                f"{self.name} answered HTTP {exc.code}.",
                retryable=exc.code == 429 or exc.code >= 500,
                status=exc.code,
            ) from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ProviderError(
                f"{self.name} could not be reached: {exc}", retryable=True
            ) from None
        except ValueError:
            raise ProviderError(f"{self.name} sent a response that is not JSON.") from None
        return _parse_reply(body)


class OpenAIProvider(OpenAICompatibleProvider):
    name = "openai"
    base_url = "https://api.openai.com/v1"
    default_model = "gpt-4o-mini"


class DeepSeekProvider(OpenAICompatibleProvider):
    name = "deepseek"
    base_url = "https://api.deepseek.com"
    # deepseek-chat supports tool calls; deepseek-reasoner does not.
    default_model = "deepseek-chat"


class OpenRouterProvider(OpenAICompatibleProvider):
    """OpenRouter's OpenAI-compatible router (D-105).

    OpenRouter forwards the request to whichever provider serves the model and
    uses the attribution headers to name this app. The default is DeepSeek's
    cheap flash snapshot; `reasoning` is off by default so a tool round stays
    fast and the reply cap is spent on the answer.
    """

    name = "openrouter"
    base_url = "https://openrouter.ai/api/v1"
    default_model = "deepseek/deepseek-v4.1-flash-1017"
    extra_headers = {
        "HTTP-Referer": "https://maasermart.com",
        "X-Title": "MaaserMart",
    }

    def _payload(self, messages: Sequence[Message], tools: Sequence[Tool]) -> dict[str, Any]:
        payload = super()._payload(messages, tools)
        if self.reasoning:
            payload["reasoning"] = {"effort": self.reasoning, "exclude": True}
        return payload

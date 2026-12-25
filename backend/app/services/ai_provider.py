"""Unified async AI provider client (Groq, Google Gemini, Ollama) with rate-limit pacing, exponential backoff, token tracking, and 1-retry schema recovery."""

import asyncio
import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.services.chunker import estimate_tokens

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class AIProviderError(Exception):
    """Base error for AI provider failures."""


class AIConfigurationError(AIProviderError):
    """Raised when required provider credentials or settings are missing."""


class AIRateLimitError(AIProviderError):
    """Raised when provider quota or rate limit is exceeded."""


class AIValidationError(AIProviderError):
    """Raised when model output fails JSON parsing or Pydantic validation after retry."""


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def add(self, prompt: int, completion: int, total: int) -> None:
        self.prompt_tokens += max(0, prompt)
        self.completion_tokens += max(0, completion)
        self.total_tokens += max(0, total or (prompt + completion))


def _parse_duration_seconds(raw: str | None) -> float | None:
    """Parse duration strings like '12.5s', '1m5.2s', '500ms', or '15' into seconds."""
    if not raw:
        return None
    s = raw.strip().lower()
    try:
        return float(s)
    except ValueError:
        pass
    total = 0.0
    matched = False
    for val, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(ms|s|m)", s):
        matched = True
        num = float(val)
        if unit == "ms":
            total += num / 1000.0
        elif unit == "s":
            total += num
        elif unit == "m":
            total += num * 60.0
    return total if matched else None


def _extract_wait_from_error_text(detail: str) -> float | None:
    """Extract wait duration from Groq error messages like 'Please try again in 14.32s'."""
    m = re.search(r"try again in\s+([0-9]+(?:\.[0-9]+)?\s*(?:ms|s|m))", detail, re.IGNORECASE)
    if m:
        return _parse_duration_seconds(m.group(1))
    return None


def _extract_json_object(raw_text: str) -> dict:
    """Extract a JSON object from raw LLM text, stripping markdown fences if present."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = text[start : end + 1]
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("Response did not contain a valid JSON object.")


class AIProviderClient:
    """Async client supporting Groq (primary), Gemini (alternative), and Ollama (optional local)."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.usage = TokenUsage()
        self._remaining_tokens: int | None = None
        self._tokens_reset_at: float = 0.0
        self._last_request_at: float = 0.0

    @property
    def provider_name(self) -> str:
        return self.settings.ai_provider.strip().lower()

    @property
    def model_name(self) -> str:
        p = self.provider_name
        if p == "groq":
            return self.settings.groq_model
        if p == "gemini":
            return self.settings.gemini_model
        if p == "ollama":
            return self.settings.ollama_model
        return "unknown"

    def check_configuration(self) -> tuple[bool, str]:
        """Verify that the active provider is configured without leaking secrets."""
        p = self.provider_name
        if p == "groq":
            if not self.settings.groq_api_key.strip():
                return False, "GROQ_API_KEY is not set in backend environment variables."
            return True, f"Groq configured ({self.settings.groq_model})"
        if p == "gemini":
            if not self.settings.gemini_api_key.strip():
                return False, "GEMINI_API_KEY is not set in backend environment variables."
            return True, f"Google Gemini configured ({self.settings.gemini_model})"
        if p == "ollama":
            return True, f"Ollama configured ({self.settings.ollama_model} at {self.settings.ollama_base_url})"
        return False, f"Unsupported AI_PROVIDER '{p}'. Choose 'groq', 'gemini', or 'ollama'."

    def _update_rate_limit_state(self, headers: httpx.Headers) -> None:
        rem = headers.get("x-ratelimit-remaining-tokens")
        if rem is not None and rem.isdigit():
            self._remaining_tokens = int(rem)
        reset_raw = headers.get("x-ratelimit-reset-tokens")
        reset_s = _parse_duration_seconds(reset_raw)
        if reset_s is not None:
            self._tokens_reset_at = time.monotonic() + min(reset_s, 65.0)

    async def _pace_before_request(
        self,
        estimated_request_tokens: int,
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        """Respect minimum request interval and proactive TPM window pacing."""
        now = time.monotonic()
        min_interval = max(0.0, self.settings.ai_min_request_interval_seconds)
        since_last = now - self._last_request_at
        if self._last_request_at > 0 and since_last < min_interval:
            await asyncio.sleep(min_interval - since_last)

        # Only pause briefly if the bucket is nearly empty (<500 tokens);
        # Groq's TPM window refills continuously, so avoid sleeping the full reset-tokens duration.
        now = time.monotonic()
        if (
            self._remaining_tokens is not None
            and self._remaining_tokens < 500
            and self._tokens_reset_at > now
        ):
            wait_s = min(6.0, (self._tokens_reset_at - now) + 0.3)
            if wait_s > 0.5:
                msg = f"Pacing {wait_s:.0f}s for AI token window..."
                logger.info(msg)
                if on_status:
                    on_status(msg)
                await asyncio.sleep(wait_s)
                self._remaining_tokens = None

    async def _call_provider(
        self,
        system_prompt: str,
        user_prompt: str,
        on_status: Callable[[str], None] | None = None,
        use_json_mode: bool = True,
    ) -> str:
        ok, msg = self.check_configuration()
        if not ok:
            raise AIConfigurationError(msg)

        p = self.provider_name
        timeout = httpx.Timeout(float(self.settings.ai_request_timeout_seconds))
        max_retries = max(1, self.settings.ai_rate_limit_max_retries)
        est_tokens = estimate_tokens(system_prompt) + estimate_tokens(user_prompt) + 700

        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(max_retries + 1):
                await self._pace_before_request(est_tokens, on_status=on_status)
                self._last_request_at = time.monotonic()
                try:
                    if p == "groq":
                        return await self._call_groq(
                            client, system_prompt, user_prompt, use_json_mode=use_json_mode
                        )
                    if p == "gemini":
                        return await self._call_gemini(client, system_prompt, user_prompt)
                    if p == "ollama":
                        return await self._call_ollama(client, system_prompt, user_prompt)
                except AIRateLimitError as rate_exc:
                    if attempt >= max_retries:
                        raise AIRateLimitError(
                            f"{rate_exc} (exhausted {max_retries} rate-limit retries; "
                            "completed chunks are saved—click Retry to resume)."
                        ) from rate_exc

                    parsed_wait = _extract_wait_from_error_text(str(rate_exc)) or 0.0
                    is_daily_quota = "tokens per day" in str(rate_exc).lower() or "(tpd)" in str(rate_exc).lower()
                    if is_daily_quota or parsed_wait > 120.0:
                        raise AIRateLimitError(
                            f"{rate_exc} (completed chunks are saved—click Retry once quota resets)."
                        ) from rate_exc
                    if attempt >= max_retries:
                        raise AIRateLimitError(
                            f"{rate_exc} (exhausted {max_retries} rate-limit retries; "
                            "completed chunks are saved—click Retry to resume)."
                        ) from rate_exc

                    exp_wait = 3.0 * (2**attempt)
                    wait_s = min(65.0, max(parsed_wait + 0.8, exp_wait))
                    wait_msg = (
                        f"Rate limit reached — waiting {wait_s:.0f}s before retry "
                        f"({attempt + 1}/{max_retries})"
                    )
                    logger.warning("%s: %s", wait_msg, rate_exc)
                    if on_status:
                        on_status(wait_msg)
                    await asyncio.sleep(wait_s)
                    self._remaining_tokens = None
                    continue
                except httpx.TimeoutException as exc:
                    raise AIProviderError(
                        f"AI provider '{p}' timed out after {self.settings.ai_request_timeout_seconds}s."
                    ) from exc
                except httpx.RequestError as exc:
                    raise AIProviderError(f"Network error contacting AI provider '{p}': {exc}") from exc

        raise AIProviderError("Unexpected AI provider failure.")

    async def _call_groq(
        self,
        client: httpx.AsyncClient,
        system_prompt: str,
        user_prompt: str,
        use_json_mode: bool = True,
    ) -> str:
        url = f"{self.settings.groq_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.groq_api_key.strip()}",
            "Content-Type": "application/json",
        }
        payload: dict = {
            "model": self.settings.groq_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 3072,
        }
        if "gpt-oss" in self.settings.groq_model.lower():
            payload["reasoning_effort"] = "low"
        if use_json_mode:
            payload["response_format"] = {"type": "json_object"}
        resp = await client.post(url, headers=headers, json=payload)
        self._update_rate_limit_state(resp.headers)
        self._handle_http_errors("groq", self.settings.groq_model, resp)
        data = resp.json()
        usage = data.get("usage") or {}
        self.usage.add(
            int(usage.get("prompt_tokens", 0)),
            int(usage.get("completion_tokens", 0)),
            int(usage.get("total_tokens", 0)),
        )
        return data["choices"][0]["message"]["content"]

    async def _call_gemini(self, client: httpx.AsyncClient, system_prompt: str, user_prompt: str) -> str:
        model = self.settings.gemini_model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        params = {"key": self.settings.gemini_api_key.strip()}
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 1200,
                "responseMimeType": "application/json",
            },
        }
        resp = await client.post(url, params=params, json=payload)
        self._handle_http_errors("gemini", model, resp)
        data = resp.json()
        meta = data.get("usageMetadata") or {}
        self.usage.add(
            int(meta.get("promptTokenCount", 0)),
            int(meta.get("candidatesTokenCount", 0)),
            int(meta.get("totalTokenCount", 0)),
        )
        candidates = data.get("candidates", [])
        if not candidates:
            raise AIProviderError("Gemini returned no response candidates.")
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(part.get("text", "") for part in parts)

    async def _call_ollama(self, client: httpx.AsyncClient, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"
        payload = {
            "model": self.settings.ollama_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1},
        }
        resp = await client.post(url, json=payload)
        self._handle_http_errors("ollama", self.settings.ollama_model, resp)
        data = resp.json()
        self.usage.add(
            int(data.get("prompt_eval_count", 0)),
            int(data.get("eval_count", 0)),
            int(data.get("prompt_eval_count", 0)) + int(data.get("eval_count", 0)),
        )
        return data.get("message", {}).get("content", "")

    def _handle_http_errors(self, provider: str, model: str, resp: httpx.Response) -> None:
        if resp.status_code == 200:
            return
        detail = ""
        try:
            err_json = resp.json()
            detail = (
                err_json.get("error", {}).get("message", "")
                if isinstance(err_json.get("error"), dict)
                else str(err_json)
            )
        except Exception:
            detail = resp.text[:300]

        if resp.status_code in (401, 403):
            raise AIConfigurationError(f"Authentication failed for {provider}: {detail or 'check your API key'}.")
        if resp.status_code == 404:
            raise AIProviderError(f"Model '{model}' is unavailable on {provider}: {detail}")
        if resp.status_code == 429:
            retry_after = resp.headers.get("retry-after") or resp.headers.get("x-ratelimit-reset-tokens")
            if retry_after and "try again in" not in detail.lower():
                detail = f"{detail} (try again in {retry_after}s)"
            raise AIRateLimitError(f"Rate limit or quota exceeded for {provider} ({model}): {detail}")
        if resp.status_code == 413:
            raise AIRateLimitError(f"Request exceeded {provider} token-per-minute/payload limit: {detail}")
        if resp.status_code == 400 and "json" in detail.lower():
            raise AIValidationError(f"{provider} JSON mode validation failed: {detail}")
        raise AIProviderError(f"{provider} API error ({resp.status_code}): {detail}")

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[T],
        on_status: Callable[[str], None] | None = None,
    ) -> T:
        """Call the AI provider, parse JSON, validate with Pydantic, and retry at most once on malformed output."""
        last_error = ""
        raw_response = ""

        for attempt in range(2):
            prompt_to_send = user_prompt
            if attempt == 1:
                prompt_to_send = (
                    f"{user_prompt}\n\n"
                    f"IMPORTANT CORRECTION: Your previous response could not be validated ({last_error}). "
                    "Return ONLY a single valid JSON object matching the exact schema."
                )

            try:
                raw_response = await self._call_provider(
                    system_prompt,
                    prompt_to_send,
                    on_status=on_status,
                    use_json_mode=(attempt == 0),
                )
            except TypeError:
                # Backward compatibility for test monkeypatches with 2-arg signature
                raw_response = await self._call_provider(system_prompt, prompt_to_send)
            except AIValidationError as exc:
                last_error = str(exc)[:300]
                logger.warning("Provider JSON mode rejected output on attempt %d: %s", attempt + 1, last_error)
                continue

            try:
                parsed = _extract_json_object(raw_response)
                return schema_model.model_validate(parsed)
            except (ValueError, json.JSONDecodeError, ValidationError) as exc:
                last_error = str(exc)[:300]
                logger.warning("AI output validation failed on attempt %d: %s", attempt + 1, last_error)

        raise AIValidationError(
            f"AI output failed structured validation after retry: {last_error}. "
            f"Raw snippet: {raw_response[:160]}"
        )

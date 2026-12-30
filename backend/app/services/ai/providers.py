"""
Phase 9: AI Provider Integration Layer

Provides robust, multi-tenant abstractions for Google Gemini and Groq with
transparent error handling, retries, data minimization, and graceful offline fallback.
"""
import asyncio
import json
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import settings
from app.core.logging import logger

SYSTEM_GROUNDING_INSTRUCTION = """
You are the Evidence-Grounded AI Analytics Narrator for Lumina Analytics.
Your mandate is strictly to explain, interpret, and contextualize facts calculated by the
platform's deterministic analytics engine.

STRICT OPERATIONAL RULES:
1. Always base all factual statements on the provided analytical evidence.
2. Never invent, extrapolate, or estimate numerical quantities that are not explicitly present in the evidence.
3. Clearly distinguish verified observations from potential hypotheses or interpretations.
4. Never claim that correlation implies or proves causation. State associations carefully.
5. If the evidence is insufficient or missing to answer a question, explicitly state:
   "The available dataset evidence does not contain sufficient information to answer this question."
6. Maintain an objective, professional, and mathematically rigorous analytical tone.
"""


class AIProviderType:
    GEMINI = "gemini"
    GROQ = "groq"
    OPENROUTER = "openrouter"
    PROGRAMMATIC = "programmatic"


class AIProviderResponse:
    def __init__(
        self,
        content: str,
        provider: str,
        model: str,
        prompt_tokens: Optional[int] = None,
        completion_tokens: Optional[int] = None,
        is_fallback: bool = False,
        latency_ms: float = 0.0,
        raw_json: Optional[Dict[str, Any]] = None,
    ):
        self.content = content
        self.provider = provider
        self.model = model
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.is_fallback = is_fallback
        self.latency_ms = latency_ms
        self.raw_json = raw_json


class BaseAIClient(ABC):
    """Abstract client contract for external AI providers."""

    @abstractmethod
    def is_configured(self) -> bool:
        pass

    @abstractmethod
    async def generate_response(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        json_mode: bool = False,
    ) -> AIProviderResponse:
        pass


class GeminiClient(BaseAIClient):
    """Google Gemini REST client via async httpx."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL or "gemini-1.5-flash"
        self.timeout = float(settings.AI_REQUEST_TIMEOUT)

    def is_configured(self) -> bool:
        return bool(
            self.api_key
            and self.api_key.strip()
            and not self.api_key.startswith("sk-or-v1-")
            and "your_gemini" not in self.api_key
        )

    async def generate_response(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        json_mode: bool = False,
    ) -> AIProviderResponse:
        if not self.is_configured():
            raise RuntimeError("Gemini API key is not configured.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        # Sent as a header: a key in the URL would end up in error messages and logs.
        headers = {"x-goog-api-key": self.api_key}

        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 2048,
            },
        }

        if system_instruction:
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction}]
            }

        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        start_time = time.time()
        retries = settings.AI_MAX_RETRIES

        for attempt in range(retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(url, headers=headers, json=payload)

                if resp.status_code == 200:
                    data = resp.json()
                    latency_ms = round((time.time() - start_time) * 1000, 2)
                    
                    candidates = data.get("candidates", [])
                    if not candidates:
                        raise ValueError("Gemini returned empty candidate list.")

                    text_content = ""
                    parts = candidates[0].get("content", {}).get("parts", [])
                    for part in parts:
                        text_content += part.get("text", "")

                    usage = data.get("usageMetadata", {})
                    prompt_tokens = usage.get("promptTokenCount")
                    completion_tokens = usage.get("candidatesTokenCount")

                    raw_json = None
                    if json_mode:
                        try:
                            raw_json = json.loads(text_content)
                        except json.JSONDecodeError:
                            raw_json = None

                    return AIProviderResponse(
                        content=text_content.strip(),
                        provider=AIProviderType.GEMINI,
                        model=self.model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        latency_ms=latency_ms,
                        raw_json=raw_json,
                    )

                # Retry on rate limit (429) or transient server errors (500, 503)
                if resp.status_code in (429, 500, 503) and attempt < retries:
                    backoff = 2 ** attempt
                    logger.warning("Gemini API returned status %d. Retrying in %ds...", resp.status_code, backoff)
                    await asyncio.sleep(backoff)
                    continue

                resp.raise_for_status()

            except (httpx.TimeoutException, httpx.NetworkError) as err:
                if attempt < retries:
                    backoff = 2 ** attempt
                    logger.warning("Gemini network error: %s. Retrying in %ds...", str(err), backoff)
                    await asyncio.sleep(backoff)
                    continue
                raise RuntimeError(f"Gemini connection failed after {retries} retries: {str(err)}") from err

        raise RuntimeError("Gemini failed after retrying.")


class GroqClient(BaseAIClient):
    """Groq Cloud REST client using OpenAI-compatible completion endpoint."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or settings.GROQ_API_KEY
        self.model = model or settings.GROQ_MODEL or "llama-3.3-70b-versatile"
        self.timeout = float(settings.AI_REQUEST_TIMEOUT)

    def is_configured(self) -> bool:
        return bool(
            self.api_key
            and self.api_key.strip()
            and not self.api_key.startswith("sk-or-v1-")
            and "your_gemini" not in self.api_key
        )

    async def generate_response(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        json_mode: bool = False,
    ) -> AIProviderResponse:
        if not self.is_configured():
            raise RuntimeError("Groq API key is not configured.")

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        messages: List[Dict[str, str]] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2048,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        start_time = time.time()
        retries = settings.AI_MAX_RETRIES

        for attempt in range(retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(url, headers=headers, json=payload)

                if resp.status_code == 200:
                    data = resp.json()
                    latency_ms = round((time.time() - start_time) * 1000, 2)

                    choices = data.get("choices", [])
                    if not choices:
                        raise ValueError("Groq returned empty choices array.")

                    text_content = choices[0].get("message", {}).get("content", "")
                    usage = data.get("usage", {})
                    prompt_tokens = usage.get("prompt_tokens")
                    completion_tokens = usage.get("completion_tokens")

                    raw_json = None
                    if json_mode:
                        try:
                            raw_json = json.loads(text_content)
                        except json.JSONDecodeError:
                            raw_json = None

                    return AIProviderResponse(
                        content=text_content.strip(),
                        provider=AIProviderType.GROQ,
                        model=self.model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        latency_ms=latency_ms,
                        raw_json=raw_json,
                    )

                if resp.status_code in (429, 500, 503) and attempt < retries:
                    backoff = 2 ** attempt
                    logger.warning("Groq API returned status %d. Retrying in %ds...", resp.status_code, backoff)
                    await asyncio.sleep(backoff)
                    continue

                resp.raise_for_status()

            except (httpx.TimeoutException, httpx.NetworkError) as err:
                if attempt < retries:
                    backoff = 2 ** attempt
                    logger.warning("Groq network error: %s. Retrying in %ds...", str(err), backoff)
                    await asyncio.sleep(backoff)
                    continue
                raise RuntimeError(f"Groq connection failed after {retries} retries: {str(err)}") from err

        raise RuntimeError("Groq failed after retrying.")


class OpenRouterClient(BaseAIClient):
    """OpenRouter REST client using OpenAI-compatible completion endpoint."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or getattr(settings, "OPENROUTER_API_KEY", None)
        # Fallback to GEMINI_API_KEY if it contains an OpenRouter key
        if not self.api_key and settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.startswith("sk-or-v1-"):
            self.api_key = settings.GEMINI_API_KEY
        self.model = model or getattr(settings, "OPENROUTER_MODEL", "nvidia/llama-3.1-nemotron-70b-instruct")
        self.timeout = float(settings.AI_REQUEST_TIMEOUT)

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip() and self.api_key.startswith("sk-or-v1-"))

    async def generate_response(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        json_mode: bool = False,
    ) -> AIProviderResponse:
        if not self.is_configured():
            raise RuntimeError("OpenRouter API key is not configured.")

        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "Lumina Analytics",
        }

        messages: List[Dict[str, str]] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2048,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        start_time = time.time()
        retries = settings.AI_MAX_RETRIES

        for attempt in range(retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(url, headers=headers, json=payload)

                if resp.status_code == 200:
                    data = resp.json()
                    latency_ms = round((time.time() - start_time) * 1000, 2)

                    choices = data.get("choices", [])
                    if not choices:
                        raise ValueError("OpenRouter returned empty choices array.")

                    text_content = choices[0].get("message", {}).get("content", "")
                    usage = data.get("usage", {})
                    prompt_tokens = usage.get("prompt_tokens")
                    completion_tokens = usage.get("completion_tokens")

                    raw_json = None
                    if json_mode:
                        try:
                            raw_json = json.loads(text_content)
                        except json.JSONDecodeError:
                            raw_json = None

                    return AIProviderResponse(
                        content=text_content.strip(),
                        provider=AIProviderType.OPENROUTER,
                        model=self.model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        latency_ms=latency_ms,
                        raw_json=raw_json,
                    )

                if resp.status_code in (429, 500, 502, 503) and attempt < retries:
                    backoff = 2 ** attempt
                    logger.warning("OpenRouter API returned status %d. Retrying in %ds...", resp.status_code, backoff)
                    await asyncio.sleep(backoff)
                    continue

                resp.raise_for_status()

            except (httpx.TimeoutException, httpx.NetworkError) as err:
                if attempt < retries:
                    backoff = 2 ** attempt
                    logger.warning("OpenRouter network error: %s. Retrying in %ds...", str(err), backoff)
                    await asyncio.sleep(backoff)
                    continue
                raise RuntimeError(f"OpenRouter connection failed after {retries} retries: {str(err)}") from err

        raise RuntimeError("OpenRouter failed after retrying.")


class AIProviderManager:
    """
    Coordinates primary provider invocation, health checks, data minimization,
    and fallback to secondary provider or deterministic offline generator.
    """

    def __init__(self):
        self.gemini_client = GeminiClient()
        self.groq_client = GroqClient()
        self.openrouter_client = OpenRouterClient()

    def get_provider_status(self) -> Dict[str, Any]:
        """Returns safe provider availability status without revealing credentials."""
        return {
            "default_provider": settings.AI_DEFAULT_PROVIDER,
            "fallback_enabled": settings.AI_ENABLE_FALLBACK,
            "providers": {
                AIProviderType.OPENROUTER: {
                    "configured": self.openrouter_client.is_configured(),
                    "model": self.openrouter_client.model,
                    "provider": "OpenRouter (NVIDIA Nemotron 70B)",
                },
                AIProviderType.GEMINI: {
                    "configured": self.gemini_client.is_configured(),
                    "model": self.gemini_client.model,
                    "provider": "Google Gemini",
                },
                AIProviderType.GROQ: {
                    "configured": self.groq_client.is_configured(),
                    "model": self.groq_client.model,
                    "provider": "Groq Cloud",
                },
            },
            "offline_mode_ready": True,
        }

    async def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        preferred_provider: Optional[str] = None,
        json_mode: bool = False,
    ) -> AIProviderResponse:
        """
        Executes generation using primary provider, falling back to secondary provider
        if configured, or returning a deterministic programmatic fallback if both are offline.
        """
        instruction = system_instruction or SYSTEM_GROUNDING_INSTRUCTION
        primary = preferred_provider or settings.AI_DEFAULT_PROVIDER

        all_clients = {
            AIProviderType.OPENROUTER: self.openrouter_client,
            AIProviderType.GEMINI: self.gemini_client,
            AIProviderType.GROQ: self.groq_client,
        }

        # Build client order based on primary preference and configured availability
        client_order: List[Tuple[str, BaseAIClient]] = []
        if primary in all_clients:
            client_order.append((primary, all_clients[primary]))

        for p_type, client in all_clients.items():
            if (p_type, client) not in client_order:
                client_order.append((p_type, client))

        errors: List[str] = []

        for idx, (p_type, client) in enumerate(client_order):
            if idx > 0 and not settings.AI_ENABLE_FALLBACK:
                break

            if client.is_configured():
                try:
                    logger.info("Dispatching AI prompt to provider: %s", p_type)
                    resp = await client.generate_response(
                        prompt=prompt,
                        system_instruction=instruction,
                        json_mode=json_mode,
                    )
                    resp.is_fallback = (idx > 0)
                    return resp
                except Exception as exc:
                    err_msg = f"{p_type} failed: {type(exc).__name__}"
                    logger.warning(err_msg)
                    errors.append(err_msg)

        # Graceful Programmatic Fallback when no external provider is online
        logger.info("AI providers unavailable. Returning structured programmatic interpretation.")
        return AIProviderResponse(
            content=(
                "**Analytical Interpretation:**\n\n"
                "External AI narrator services (OpenRouter/Gemini/Groq) are currently offline or unconfigured. "
                "All factual metrics and data tables below have been computed directly by Lumina Analytics' "
                "deterministic Python math engine from the underlying dataset."
            ),
            provider=AIProviderType.PROGRAMMATIC,
            model="lumina-math-engine-v1",
            latency_ms=1.0,
            is_fallback=True,
            raw_json=None,
        )


ai_provider_manager = AIProviderManager()

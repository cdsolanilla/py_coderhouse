"""Implementaciones concretas con los SDK oficiales asíncronos: AsyncOpenAI y AsyncAnthropic."""

import logging
from collections.abc import AsyncIterator

import anthropic
import openai
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

from base import BaseLLMClient
from schemas import ChatMessage, LLMResponse, ModelConfig

log = logging.getLogger(__name__)


class OpenAIClient(BaseLLMClient):
    provider = "openai"
    sdk = openai

    def __init__(self, config: ModelConfig, api_key: str | None = None) -> None:
        super().__init__(config)
        # max_retries: el SDK reintenta solo, con backoff, ante 429, errores de red y 5xx.
        self._client = AsyncOpenAI(
            api_key=api_key, timeout=config.timeout, max_retries=config.max_retries
        )

    def _params(self, messages: list[ChatMessage]) -> dict:
        return {
            "model": self.config.model,
            "messages": [m.model_dump() for m in messages],
            "temperature": self.config.temperature,
            "max_completion_tokens": self.config.max_tokens,
        }

    async def generate(self, messages: list[ChatMessage]) -> LLMResponse:
        try:
            resp = await self._client.chat.completions.create(**self._params(messages))
        except openai.APIError as exc:
            return self._error_response(exc)
        return LLMResponse(
            provider=self.provider,
            model=resp.model,
            ok=True,
            content=resp.choices[0].message.content or "",
        )

    async def stream(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        try:
            response_stream = await self._client.chat.completions.create(
                **self._params(messages), stream=True
            )
            async for chunk in response_stream:
                if chunk.choices and (token := chunk.choices[0].delta.content):
                    yield token
        except openai.APIError as exc:
            yield self._error_chunk(exc)

    async def aclose(self) -> None:
        await self._client.close()


class AnthropicClient(BaseLLMClient):
    provider = "anthropic"
    sdk = anthropic

    # Modelos que aceptan el fallback del lado del servidor: si el modelo rechaza
    # la consulta por sus filtros de seguridad, la API la reintenta con otro modelo.
    _FALLBACK_MODELS = {
        "claude-opus-5-5",
        "claude-opus-5",
        "claude-sonnet-5-5",
        "claude-fable-5-2",
        "claude-fable-5-1",
    }
    _FALLBACK_BETA = "server-side-fallback-2026-07-01"

    def __init__(self, config: ModelConfig, api_key: str | None = None) -> None:
        super().__init__(config)
        self._client = AsyncAnthropic(
            api_key=api_key, timeout=config.timeout, max_retries=config.max_retries
        )
        if "temperature" in config.model_fields_set:
            # Desde la versión de API 2026-10-21, la API de Anthropic responde 400 si se
            # envía temperature, en todos los modelos. Se valida igual pero no se envía.
            log.warning("Anthropic no admite 'temperature': se ignora el valor %s.", config.temperature)

    def _params(self, messages: list[ChatMessage]) -> dict:
        # Anthropic recibe las instrucciones de sistema aparte, no dentro de messages.
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        params = {
            "model": self.config.model,
            "max_tokens": self.config.max_tokens,
            "messages": [m.model_dump() for m in messages if m.role != "system"],
        }
        if system:
            params["system"] = system
        if self.config.model in self._FALLBACK_MODELS:
            params["betas"] = [self._FALLBACK_BETA]
            params["fallbacks"] = "default"
        return params

    def _refusal(self) -> LLMResponse:
        return LLMResponse(
            provider=self.provider,
            model=self.config.model,
            ok=False,
            error_type="refusal",
            error="El modelo rechazó la consulta por sus políticas de seguridad.",
        )

    async def generate(self, messages: list[ChatMessage]) -> LLMResponse:
        try:
            resp = await self._client.beta.messages.create(**self._params(messages))
        except anthropic.APIError as exc:
            return self._error_response(exc)
        if resp.stop_reason == "refusal":
            return self._refusal()
        text = "".join(block.text for block in resp.content if block.type == "text")
        return LLMResponse(provider=self.provider, model=resp.model, ok=True, content=text)

    async def stream(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        try:
            async with self._client.beta.messages.stream(**self._params(messages)) as s:
                async for token in s.text_stream:
                    yield token
                final = await s.get_final_message()
            if final.stop_reason == "refusal":
                yield f"\n[error:refusal] {self._refusal().error}"
        except anthropic.APIError as exc:
            yield self._error_chunk(exc)

    async def aclose(self) -> None:
        await self._client.close()

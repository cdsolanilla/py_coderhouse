"""Interfaz común para todos los proveedores de LLM."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from types import ModuleType
from typing import ClassVar

from schemas import ChatMessage, ErrorKind, LLMResponse, ModelConfig


class BaseLLMClient(ABC):
    """Clase base abstracta: cada proveedor implementa generate() y stream().

    Los dos SDK oficiales (openai y anthropic) exponen las mismas clases de error
    (RateLimitError, APIConnectionError, AuthenticationError, ...), así que la
    clasificación de errores vive acá y cada subclase solo indica su módulo en `sdk`.
    """

    provider: ClassVar[str]
    sdk: ClassVar[ModuleType]

    def __init__(self, config: ModelConfig) -> None:
        self.config = config

    @abstractmethod
    async def generate(self, messages: list[ChatMessage]) -> LLMResponse:
        """Devuelve la respuesta completa. Nunca lanza errores de la API: los devuelve en LLMResponse."""

    @abstractmethod
    async def stream(self, messages: list[ChatMessage]) -> AsyncIterator[str]:
        """Devuelve los tokens a medida que llegan. Si algo falla, el último fragmento es el mensaje de error."""
        raise NotImplementedError
        yield  # convierte el método en generador asíncrono (nunca se ejecuta)

    @abstractmethod
    async def aclose(self) -> None:
        """Cierra las conexiones HTTP del cliente del SDK."""

    async def __aenter__(self) -> "BaseLLMClient":
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.aclose()

    # --- Manejo de errores compartido ---

    def _classify(self, exc: Exception) -> tuple[ErrorKind, str]:
        """Traduce una excepción del SDK a un tipo de error y un mensaje legible."""
        sdk = self.sdk
        if isinstance(exc, sdk.RateLimitError):
            return "rate_limit", "Límite de tasa o de cuota alcanzado (429), aun después de reintentar."
        if isinstance(exc, sdk.APIConnectionError):  # incluye APITimeoutError
            return "network", "Error de red o timeout al conectar con el proveedor."
        if isinstance(exc, (sdk.AuthenticationError, sdk.PermissionDeniedError)):
            return "auth", "API key inválida o sin permisos."
        if isinstance(exc, sdk.APIStatusError):
            return "api_error", f"El proveedor respondió con error {exc.status_code}: {exc.message}"
        return "api_error", f"Error del SDK: {exc}"

    def _error_response(self, exc: Exception) -> LLMResponse:
        kind, message = self._classify(exc)
        return LLMResponse(
            provider=self.provider,
            model=self.config.model,
            ok=False,
            error_type=kind,
            error=message,
        )

    def _error_chunk(self, exc: Exception) -> str:
        kind, message = self._classify(exc)
        return f"\n[error:{kind}] {message}"

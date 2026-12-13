"""Modelos de Pydantic: estructura de los mensajes, de la configuración y de las respuestas."""

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant"]
ErrorKind = Literal["rate_limit", "network", "auth", "refusal", "api_error"]


class ChatMessage(BaseModel):
    """Un mensaje de la conversación."""

    role: Role
    content: str = Field(min_length=1)


class ModelConfig(BaseModel):
    """Configuración del modelo, validada antes de llamar al proveedor."""

    model: str = Field(min_length=1)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, gt=0)
    timeout: float = Field(default=60.0, gt=0, description="Segundos por request.")
    max_retries: int = Field(
        default=2, ge=0, description="Reintentos automáticos del SDK (429, red, 5xx)."
    )


class LLMResponse(BaseModel):
    """Respuesta unificada: la misma forma para cualquier proveedor, haya salido bien o no."""

    provider: str
    model: str
    ok: bool
    content: str = ""
    error_type: ErrorKind | None = None
    error: str | None = None

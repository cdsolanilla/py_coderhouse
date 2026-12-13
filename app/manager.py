"""Gestor de proveedores: lee la configuración del entorno y devuelve el cliente que corresponde."""

import os

from pydantic import ValidationError

from base import BaseLLMClient
from providers import AnthropicClient, OpenAIClient
from schemas import ModelConfig


class ConfigError(Exception):
    """Configuración inválida o incompleta (proveedor, API key, parámetros del modelo)."""


class AsyncLLMManager:
    # proveedor -> (clase, variable de la API key, variable del modelo, modelo por defecto)
    PROVIDERS: dict[str, tuple[type[BaseLLMClient], str, str, str]] = {
        "openai": (OpenAIClient, "OPENAI_API_KEY", "OPENAI_MODEL", "gpt-4o-mini"),
        "anthropic": (AnthropicClient, "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "claude-opus-5-5"),
    }

    def __init__(self, provider: str | None = None) -> None:
        self.provider = (provider or os.getenv("LLM_PROVIDER", "")).strip().lower()
        if self.provider not in self.PROVIDERS:
            opciones = ", ".join(self.PROVIDERS)
            raise ConfigError(f"LLM_PROVIDER='{self.provider}' no es válido. Opciones: {opciones}.")

    def build_config(self) -> ModelConfig:
        _, _, model_var, default_model = self.PROVIDERS[self.provider]
        raw = {
            "model": os.getenv(model_var, default_model),
            "temperature": os.getenv("LLM_TEMPERATURE"),
            "max_tokens": os.getenv("LLM_MAX_TOKENS"),
        }
        try:
            # Las variables que no están definidas toman el valor por defecto del modelo.
            return ModelConfig(**{k: v for k, v in raw.items() if v is not None})
        except ValidationError as exc:
            raise ConfigError(f"Configuración del modelo inválida:\n{exc}") from exc

    def get_client(self) -> BaseLLMClient:
        client_cls, key_var, _, _ = self.PROVIDERS[self.provider]
        api_key = os.getenv(key_var)
        if not api_key:
            raise ConfigError(f"Falta {key_var} en el entorno o en el archivo .env.")
        return client_cls(self.build_config(), api_key=api_key)

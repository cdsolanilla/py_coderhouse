# Pre-entrega 1: Unified Async LLM Client

Cliente asíncrono con una interfaz común para OpenAI y Anthropic. Tiene generación completa, streaming de tokens, validación con Pydantic y manejo de errores sin cortar el programa.

## Estructura

| Archivo | Contenido |
|---|---|
| `app/schemas.py` | Modelos de Pydantic: `ChatMessage` (role, content), `ModelConfig` (temperatura entre 0 y 2, `max_tokens` > 0) y `LLMResponse` (respuesta unificada). |
| `app/base.py` | `BaseLLMClient`: clase base abstracta con `async generate()` y `async stream()`, más la clasificación de errores compartida. |
| `app/providers.py` | `OpenAIClient` (`AsyncOpenAI`) y `AnthropicClient` (`AsyncAnthropic`). |
| `app/manager.py` | `AsyncLLMManager`: lee `LLM_PROVIDER` y devuelve el cliente que corresponde. |
| `app/main.py` | Script de validación: pregunta "¿Qué es la entropía?" en modo normal y en streaming. |

## Cómo ejecutar `main.py`

Requiere Python 3.12 o superior. Desde la raíz del repositorio:

```bash
# 1. Crear y activar el entorno virtual
python3.12 -m venv .venv
source .venv/bin/activate          # en Windows: .venv\Scripts\activate

# 2. Instalar dependencias (openai, anthropic, pydantic, python-dotenv)
pip install -r requirements.txt

# 3. Configurar las variables de entorno
cp app/.env.example app/.env       # y completar app/.env

# 4. Ejecutar el script de prueba
python app/main.py
```

El script hace la misma pregunta dos veces. Primero imprime la respuesta completa (`generate`) y después la va imprimiendo a medida que llegan los fragmentos (`stream`).

Para cambiar de proveedor alcanza con cambiar `LLM_PROVIDER` a `openai` o `anthropic`. El código no cambia.

## Variables de entorno

| Variable | Obligatoria | Descripción |
|---|---|---|
| `LLM_PROVIDER` | Sí | `openai` o `anthropic`. |
| `OPENAI_API_KEY` | Si `LLM_PROVIDER=openai` | API key de OpenAI. |
| `ANTHROPIC_API_KEY` | Si `LLM_PROVIDER=anthropic` | API key de Anthropic. |
| `OPENAI_MODEL` | No | Modelo de OpenAI. Por defecto `gpt-4o-mini`. |
| `ANTHROPIC_MODEL` | No | Modelo de Anthropic. Por defecto `claude-opus-5-5`. |
| `LLM_TEMPERATURE` | No | Entre 0 y 2. Por defecto 0.7. Anthropic la ignora (ver abajo). |
| `LLM_MAX_TOKENS` | No | Mayor que 0. Por defecto 2048. |

Las variables se leen de `app/.env`. Ese archivo no se sube al repositorio, porque está en el `.gitignore`. `.env.example` sirve de plantilla.

## Decisiones de diseño

- **Todo asíncrono:** se usan solo los clientes asíncronos de los SDK, con `await`, y `stream()` es un generador asíncrono (`yield` dentro de `async for`). Ninguna llamada bloquea el event loop.
- **Errores controlados:** `generate()` nunca lanza errores de la API. Devuelve un `LLMResponse` con `ok=False`, un `error_type` (`rate_limit`, `network`, `auth`, `refusal`, `api_error`) y un mensaje. En `stream()`, el error llega como último fragmento con la forma `[error:tipo] mensaje`. Una API key inválida o la cuota agotada no cortan el programa.
- **Reintentos:** los SDK reintentan solos, con backoff exponencial, ante 429, errores de red y errores 5xx (`max_retries` en `ModelConfig`, 2 por defecto). Si después de reintentar sigue fallando, se devuelve el mensaje controlado.
- **Errores de configuración:** un proveedor inválido, una API key faltante o parámetros fuera de rango lanzan `ConfigError` al crear el cliente, y `main.py` lo informa sin traceback.
- **Temperatura en Anthropic:** la API actual de Anthropic rechaza el parámetro `temperature` (responde 400). `ModelConfig` la valida igual, porque OpenAI sí la usa, pero `AnthropicClient` no la envía y avisa por log si se configuró.
- **Mensajes de sistema:** OpenAI los recibe dentro de `messages`. Anthropic los recibe aparte, en `system`. `AnthropicClient` hace esa conversión, así que la interfaz es la misma para los dos.
- **Rechazos de Anthropic:** si el modelo rechaza una consulta por sus políticas de seguridad, en los modelos que lo admiten la API reintenta con otro modelo (fallback del lado del servidor). Si igual la rechaza, se devuelve como error `refusal`.

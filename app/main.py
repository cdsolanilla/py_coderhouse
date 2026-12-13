"""Script de validación: una pregunta corta en modo normal y en modo streaming."""

import asyncio
import logging
import time
from pathlib import Path

from dotenv import load_dotenv

from manager import AsyncLLMManager, ConfigError
from schemas import ChatMessage

PREGUNTA = "¿Qué es la entropía?"


async def main() -> None:
    load_dotenv(Path(__file__).parent / ".env")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s | %(message)s")

    try:
        manager = AsyncLLMManager()
        client = manager.get_client()
    except ConfigError as exc:
        print(f"Error de configuración: {exc}")
        return

    messages = [
        ChatMessage(role="system", content="Respondé en español, en un párrafo breve."),
        ChatMessage(role="user", content=PREGUNTA),
    ]

    async with client:
        print(f"Proveedor: {manager.provider} | Modelo: {client.config.model}")
        print(f"Pregunta: {PREGUNTA}\n")

        print("=== Modo normal (generate) ===")
        inicio = time.perf_counter()
        resp = await client.generate(messages)
        if resp.ok:
            print(resp.content)
        else:
            print(f"[{resp.error_type}] {resp.error}")
        print(f"({time.perf_counter() - inicio:.2f}s)\n")

        print("=== Modo streaming (stream) ===")
        inicio = time.perf_counter()
        async for token in client.stream(messages):
            print(token, end="", flush=True)
        print(f"\n({time.perf_counter() - inicio:.2f}s)")


if __name__ == "__main__":
    asyncio.run(main())

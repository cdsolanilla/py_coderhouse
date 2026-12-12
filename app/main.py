import asyncio
import logging
import random
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s.%(msecs)03d | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("orquestador")

TIMEOUT_S = 2.0


# --- 1. Simulamos llamadas a distintos modelos (I/O-bound) ---
async def _fake_model(name: str, latency: float) -> dict:
    log.info(f"[{name}] inicia (latencia simulada {latency:.2f}s)")
    await asyncio.sleep(latency)                 # await, NO time.sleep (bloquearía el loop)
    log.info(f"[{name}] termina")
    return {"model": name, "ok": True, "latency": latency}

async def gpt_4_call() -> dict:
    return await _fake_model("gpt-4", 0.8)

async def claude_3_call() -> dict:
    return await _fake_model("claude-3", 1.5)

async def local_llama_call() -> dict:
    return await _fake_model("local-llama", 3.0)  # supera el timeout a propósito


# --- 2. Wrapper de resiliencia: semáforo + timeout + captura de error ---
async def run_with_limits(name: str, coro_fn, sem: asyncio.Semaphore | None = None) -> dict:
    async def _run() -> dict:
        try:
            async with asyncio.timeout(TIMEOUT_S):   # el timeout corre DENTRO del semáforo
                return await coro_fn()
        except TimeoutError:
            log.warning(f"[{name}] TIMEOUT: superó {TIMEOUT_S}s")
            return {"model": name, "ok": False, "error": "timeout"}

    if sem is None:
        return await _run()
    async with sem:                                  # respeta el límite de concurrencia
        return await _run()


# --- 3. Demo A: las 3 llamadas disparadas a la vez con gather ---
async def demo_modelos() -> list[dict]:
    log.info("=== Demo A: 3 modelos en paralelo ===")
    return await asyncio.gather(
        run_with_limits("gpt-4", gpt_4_call),
        run_with_limits("claude-3", claude_3_call),
        run_with_limits("local-llama", local_llama_call),
        return_exceptions=True,
    )


# --- 4. Demo B: 10 simulaciones, máximo 2 a la vez ---
async def demo_semaforo(n: int = 10, limite: int = 2) -> list[dict]:
    log.info(f"=== Demo B: {n} llamadas, máximo {limite} concurrentes ===")
    sem = asyncio.Semaphore(limite)

    def make_call(i: int):
        return lambda: _fake_model(f"sim-{i}", random.uniform(0.3, 2.5))

    tasks = [run_with_limits(f"sim-{i}", make_call(i), sem) for i in range(n)]
    return await asyncio.gather(*tasks, return_exceptions=True)


def resumen(titulo: str, resultados: list, elapsed: float) -> None:
    ok = [r for r in resultados if isinstance(r, dict) and r.get("ok")]
    fallidos = [r for r in resultados if not (isinstance(r, dict) and r.get("ok"))]
    print(f"\n{titulo}: OK {len(ok)}/{len(resultados)} en {elapsed:.2f}s")
    for f in fallidos:
        if isinstance(f, dict):
            print(f"  Falló: {f['model']} -> {f['error']}")
        else:
            print(f"  Falló con excepción: {f!r}")
    print()


# --- 5. Punto de entrada ---
async def main():
    inicio = time.perf_counter()
    resultados = await demo_modelos()
    resumen("Demo A", resultados, time.perf_counter() - inicio)

    inicio = time.perf_counter()
    resultados = await demo_semaforo()
    resumen("Demo B", resultados, time.perf_counter() - inicio)


if __name__ == "__main__":
    asyncio.run(main())

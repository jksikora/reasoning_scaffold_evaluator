"""Jedyne miejsce, w którym wywoływany jest model językowy (Ollama).

Konfiguracja przez zmienne środowiskowe:
  OLLAMA_MODEL (domyślnie phi3:mini), OLLAMA_BASE_URL (domyślnie http://localhost:11434),
  OLLAMA_TEMPERATURE (0.2), OLLAMA_NUM_CTX (8192).
"""
import os
import time

import ollama

MODEL = os.getenv("OLLAMA_MODEL", "phi3:mini")
TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))
# Domyślny kontekst Ollamy (2-4 tys. tokenów) po cichu ucina długie prompty, stąd jawna wartość.
NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
# Ograniczenie długości odpowiedzi: przy wymuszonym JSON-ie mały model potrafi się zapętlić.
NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "4096"))
# Gemma 4 accepts Ollama's native think=False parameter. None preserves the
# model default for existing experiments.
_think_setting = os.getenv("OLLAMA_THINK")
THINK = None if _think_setting is None else _think_setting.lower() in ("1", "true", "yes", "on")

BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
_client = ollama.Client(host=BASE_URL)


def model_info():
    """Dokładna wersja modelu (nazwa i skrót pliku) do zapisania w wynikach."""
    for m in _client.list().models:
        if m.model == MODEL:
            return {"model": MODEL, "digest": m.digest, "temperature": TEMPERATURE, "num_ctx": NUM_CTX,
                    "num_predict": NUM_PREDICT, "think": THINK, "base_url": BASE_URL}
    raise RuntimeError(f"Model {MODEL} nie jest dostępny w Ollamie (ollama pull {MODEL})")


def chat(prompt, schema=None, *, seed=None):
    """Jedno wywołanie. schema: schemat JSON wymuszający format odpowiedzi albo None (tekst)."""
    start = time.time()
    options = {"temperature": TEMPERATURE, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT}
    if seed is not None:
        options["seed"] = seed
    response = _client.chat(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        format=schema,
        think=THINK,
        options=options,
    )
    return {
        "text": response.message.content,
        "prompt_tokens": response.prompt_eval_count or 0,
        "output_tokens": response.eval_count or 0,
        "seconds": round(time.time() - start, 2),
        "done_reason": response.done_reason,
    }

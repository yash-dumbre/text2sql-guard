import time
import httpx
from pydantic import BaseModel
from google import genai
from google.genai import types, errors
from app.config import settings

TIMEOUT_MS = 15_000                      # per-call HTTP timeout
COOLDOWN_S = {429: 30, 500: 20, 503: 20, 504: 20}
MAX_WAIT_S = 30                          # never sleep longer than this

_client = None
_cooldown: dict[str, float] = {}         # model -> time it is usable again
_dead: set[str] = set()                  # models that returned 404


def _get_client():
    global _client
    if _client is None:
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is empty. Put it in .env next to app/")
        _client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=TIMEOUT_MS),
        )
    return _client


def _chain() -> list[str]:
    names = [m.strip() for m in settings.gemini_models.split(",") if m.strip()]
    return [m for m in names if m not in _dead]


def generate(prompt: str, schema: type[BaseModel]) -> tuple[BaseModel, int]:
    client = _get_client()
    last = None
    for _ in range(2):                   # at most one short wait-and-retry round
        models = _chain()
        if not models:
            raise RuntimeError("No usable Gemini models (all returned 404)") from last
        now = time.time()
        ready = [m for m in models if _cooldown.get(m, 0) <= now]
        if not ready:
            wait = min(_cooldown[m] for m in models) - now
            if wait > MAX_WAIT_S:
                break
            time.sleep(max(wait, 0) + 0.1)
            continue
        for model in ready:
            t0 = time.time()
            try:
                r = client.models.generate_content(
                    model=model, contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema, temperature=0))
                out = r.parsed or schema.model_validate_json(r.text)
                print(f"[llm] {model} {time.time()-t0:.1f}s ok")
                return out, (r.usage_metadata.prompt_token_count or 0)
            except errors.APIError as e:
                print(f"[llm] {model} {time.time()-t0:.1f}s {e.code}")
                if e.code == 404:
                    _dead.add(model)
                    last = e
                    continue
                if e.code in COOLDOWN_S:
                    _cooldown[model] = time.time() + COOLDOWN_S[e.code]
                    last = e
                    continue
                raise
            except (httpx.TimeoutException, httpx.TransportError) as e:
                print(f"[llm] {model} {time.time()-t0:.1f}s network/timeout")
                _cooldown[model] = time.time() + 20
                last = e
                continue
            except Exception as e:           # bad JSON / schema mismatch: try next model
                print(f"[llm] {model} {time.time()-t0:.1f}s bad output: {str(e)[:80]}")
                last = e
                continue
    raise RuntimeError("All Gemini models unavailable") from last
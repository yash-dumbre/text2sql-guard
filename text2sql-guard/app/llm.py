import time
from pydantic import BaseModel
from google import genai
from google.genai import types, errors
from app.config import settings

_client = genai.Client(api_key=settings.gemini_api_key)
_cooldown: dict[str, float] = {}

def generate(prompt: str, schema: type[BaseModel]) -> tuple[BaseModel, int]:
    last = None
    for model in [m.strip() for m in settings.gemini_models.split(",")]:
        if _cooldown.get(model, 0) > time.time():
            continue
        try:
            r = _client.models.generate_content(
                model=model, contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema, temperature=0))
            out = r.parsed or schema.model_validate_json(r.text)
            return out, (r.usage_metadata.prompt_token_count or 0)
        except errors.APIError as e:
            if e.code in (429, 500, 503, 504):
                _cooldown[model] = time.time() + 600
                last = e
                continue
            raise
    raise RuntimeError("All Gemini models unavailable") from last
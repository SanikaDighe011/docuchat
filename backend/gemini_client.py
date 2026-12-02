import os
import time

from dotenv import load_dotenv

load_dotenv(override=True)  # the key in backend/.env always wins

from google import genai
from google.genai import types

PREFERRED = "gemini-3.8-flash"
REQUEST_TIMEOUT_MS = 30000   # one call may take at most 30 seconds


class GeminiError(Exception):
    pass


_client = None
_models = None


def _get_client():
    global _client
    if _client is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise GeminiError("GEMINI_API_KEY is missing in backend/.env")
        _client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
        )
    return _client


def _get_models():
    """The preferred model first, then other Flash models this key can use."""
    global _models
    if _models is None:
        names = []
        try:
            for m in _get_client().models.list():
                if "generateContent" in (m.supported_actions or []):
                    names.append(m.name.replace("models/", ""))
        except GeminiError:
            raise
        except Exception:
            pass
        others = [
            n for n in names
            if "flash" in n and "image" not in n and "tts" not in n and n != PREFERRED
        ]
        _models = [PREFERRED] + others[:3]
    return _models


def _is_temporary(message: str) -> bool:
    low = message.lower()
    codes = ("503", "429", "404", "500")
    words = ("timed out", "timeout", "deadline", "unavailable", "overloaded")
    return any(c in message for c in codes) or any(w in low for w in words)


def generate(prompt: str, rounds: int = 2, max_seconds: int = 75) -> str:
    """Ask Gemini. Gives up after max_seconds so a request never hangs."""
    deadline = time.monotonic() + max_seconds
    last = ""

    for round_no in range(rounds):
        for name in _get_models():
            if time.monotonic() > deadline:
                raise GeminiError("The AI service is busy right now. Please try again in a minute.")
            try:
                response = _get_client().models.generate_content(model=name, contents=prompt)
                if response.text:
                    return response.text
                last = "Empty response"
            except GeminiError:
                raise
            except Exception as e:
                last = str(e)
                if "API key" in last or "API_KEY" in last:
                    raise GeminiError(
                        "Gemini rejected the API key. Check GEMINI_API_KEY in backend/.env."
                    )
                if _is_temporary(last):
                    continue                      # busy or unavailable: try the next model
                raise GeminiError(f"Gemini error: {last[:300]}")

        remaining = deadline - time.monotonic()
        if round_no < rounds - 1 and remaining > 5:
            time.sleep(min(5 * (round_no + 1), remaining - 1))

    raise GeminiError("The AI service is busy right now. Please try again in a minute.")
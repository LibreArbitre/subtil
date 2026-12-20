"""Client minimal pour les API compatibles OpenAI : Ollama Cloud, OpenRouter, ou Ollama / llama.cpp en local."""

import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

OPENROUTER = "https://openrouter.ai/api/v1"


class ChatModel:
    def __init__(self, model: str, base_url: str = OPENROUTER, api_key_env: str = "OPENROUTER_API_KEY",
                 temperature: float = 0.3, timeout: float = 900.0, retries: int = 3,
                 reasoning_effort: str | None = None):
        self.model = model
        # « none » coupe la réflexion des modèles qui en ont une (Qwen3.5 et dérivés sous Ollama) :
        # inutile pour traduire, et des centaines de jetons en plus par requête.
        self.reasoning_effort = reasoning_effort
        self.base_url = base_url.rstrip("/")
        self.api_key = os.environ.get(api_key_env, "")
        self.temperature = temperature
        self.timeout = timeout
        self.retries = retries
        local = urlparse(self.base_url).hostname in {"localhost", "127.0.0.1", "::1"}
        # Ce qui sort de la machine : le texte des dialogues, jamais l'audio ni la vidéo.
        self.sends: frozenset[str] = frozenset() if local else frozenset({"texte"})
        self.openrouter = urlparse(self.base_url).hostname == "openrouter.ai"
        self.cost: float | None = 0.0 if self.openrouter else None  # dollars dépensés, si le service le dit
        if not local and not self.api_key:
            raise RuntimeError(f"Clé API absente : définir {api_key_env} dans l'environnement ou le fichier .env.")

    def complete(self, messages: list[dict]) -> str:
        payload = {"model": self.model, "messages": messages, "temperature": self.temperature}
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        if self.openrouter:
            payload["usage"] = {"include": True}  # coût réel de chaque requête, pour l'estimation
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json", "X-Title": "Subtil"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        for attempt in range(self.retries):
            request = urllib.request.Request(f"{self.base_url}/chat/completions", body, headers)
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = json.loads(response.read())
                if self.cost is not None:
                    self.cost += float((data.get("usage") or {}).get("cost") or 0.0)
                return data["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", errors="replace")[:500]
                # Requête refusée (4xx sauf 429) : la refaire à l'identique ne changera rien.
                if 400 <= e.code < 500 and e.code != 429 or attempt == self.retries - 1:
                    raise RuntimeError(f"Appel à {self.model} refusé ({e.code}) : {detail}") from e
                time.sleep(5 * (attempt + 1))
            except (urllib.error.URLError, TimeoutError, KeyError) as e:
                if attempt == self.retries - 1:
                    raise RuntimeError(f"Appel à {self.model} en échec : {e}") from e
                time.sleep(5 * (attempt + 1))
        raise AssertionError("inatteignable")

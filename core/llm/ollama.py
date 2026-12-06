"""Ollama LLM provider for the ingestion pipeline.

Spec: openspec/changes/add-glossary-reliability/specs/llm-providers/spec.md
"""

import time
from typing import Any, Dict, Optional

import httpx

TIMEOUT_SEGUNDOS = 60.0
ESPERA_REINTENTO_SEGUNDOS = 2.0


class OllamaProvider:
    """Minimal Ollama client implementing the ``LLMProvider`` protocol.

    Transport failures and unusable payloads surface as ``ValueError`` so the
    CLI can present them as clear messages without tracebacks. Timeouts and 5xx
    responses are retried once, after a 2-second backoff.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        client: Optional[httpx.Client] = None,
        timeout: float = TIMEOUT_SEGUNDOS,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._client = client

    def _enviar(self, url: str, payload: Dict[str, Any]) -> httpx.Response:
        if self._client is not None:
            return self._client.post(url, json=payload, timeout=self.timeout)
        with httpx.Client(timeout=self.timeout) as cliente:
            return cliente.post(url, json=payload)

    def generar(self, prompt: str) -> str:
        """Return the ``response`` field produced by Ollama for ``prompt``."""
        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }
        url = f"{self.base_url}/api/generate"

        for intento in range(2):
            if intento:
                time.sleep(ESPERA_REINTENTO_SEGUNDOS)
            try:
                respuesta = self._enviar(url, payload)
                respuesta.raise_for_status()
            except httpx.TimeoutException as exc:
                if intento == 0:
                    continue
                raise ValueError(
                    "No se pudo contactar con Ollama en "
                    f"{self.base_url} tras reintento: {exc}"
                ) from exc
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code >= 500 and intento == 0:
                    continue
                raise ValueError(
                    f"No se pudo contactar con Ollama en {self.base_url}: {exc}"
                ) from exc
            except httpx.HTTPError as exc:
                raise ValueError(
                    f"No se pudo contactar con Ollama en {self.base_url}: {exc}"
                ) from exc

            datos = respuesta.json()
            contenido = datos.get("response") if isinstance(datos, dict) else None
            if not isinstance(contenido, str):
                raise ValueError(
                    "La respuesta de Ollama no contiene el campo 'response'"
                )
            return contenido

        raise ValueError(  # pragma: no cover - el bucle siempre retorna o lanza
            f"No se pudo contactar con Ollama en {self.base_url}"
        )

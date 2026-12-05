"""Ollama LLM provider for the ingestion pipeline.

Spec: openspec/changes/add-cli-layer/specs/llm-providers/spec.md
"""

from typing import Any, Dict, Optional

import httpx


class OllamaProvider:
    """Minimal Ollama client implementing the ``LLMProvider`` protocol.

    Transport failures and unusable payloads surface as ``ValueError`` so the
    CLI can present them as clear messages without tracebacks.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        client: Optional[httpx.Client] = None,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._client = client

    def generar(self, prompt: str) -> str:
        """Return the ``response`` field produced by Ollama for ``prompt``."""
        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }
        url = f"{self.base_url}/api/generate"

        try:
            if self._client is not None:
                respuesta = self._client.post(url, json=payload)
            else:
                with httpx.Client(timeout=self.timeout) as cliente:
                    respuesta = cliente.post(url, json=payload)
            respuesta.raise_for_status()
        except httpx.HTTPError as exc:
            raise ValueError(
                f"No se pudo contactar con Ollama en {self.base_url}: {exc}"
            ) from exc

        datos = respuesta.json()
        contenido = datos.get("response") if isinstance(datos, dict) else None
        if not isinstance(contenido, str):
            raise ValueError("La respuesta de Ollama no contiene el campo 'response'")
        return contenido

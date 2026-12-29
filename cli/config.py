"""Project configuration models and I/O for the CLI.

Spec: openspec/changes/add-cli-setup/specs/cli-layer/spec.md
"""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

CONFIG_FILENAME = "config.yaml"

CONFIG_BASICO = """version: "1.0"
llm:
  default_provider: ollama
  providers:
    ollama:
      enabled: true
      model: qwen2.5:7b
      base_url: http://localhost:11434
"""


class ProviderConfig(BaseModel):
    """Configuration of a single LLM provider."""

    model_config = {"extra": "forbid"}

    enabled: bool = True
    model: str
    base_url: str | None = None
    api_key_env: str | None = None  # environment variable holding the API key


class LLMConfig(BaseModel):
    """LLM selection: the default provider and the known providers."""

    model_config = {"extra": "forbid"}

    default_provider: str
    providers: dict[str, ProviderConfig]

    @model_validator(mode="after")
    def validar_default_provider(self) -> "LLMConfig":
        if self.default_provider not in self.providers:
            raise ValueError(
                f"default_provider '{self.default_provider}' no está definido "
                "en providers"
            )
        if not self.providers[self.default_provider].enabled:
            raise ValueError(
                f"El provider '{self.default_provider}' está deshabilitado. "
                "Ejecuta 'oc setup' para reconfigurarlo."
            )
        return self


class ComplianceConfig(BaseModel):
    """Aviso de cumplimiento para borradores de ``oc queue process --apply``.

    Spec: openspec/changes/add-queue-command/specs/core-queue/spec.md
    """

    model_config = {"extra": "forbid"}

    framework: Literal["none", "fjhsb", "custom"] = "none"
    custom_notice: str | None = None

    @model_validator(mode="after")
    def validar_custom(self) -> "ComplianceConfig":
        if self.framework == "custom":
            if not self.custom_notice or not self.custom_notice.strip():
                raise ValueError(
                    "'compliance.custom_notice' es obligatorio y no puede estar vacío "
                    "cuando framework es 'custom'"
                )
            if "-->" in self.custom_notice:
                raise ValueError("'compliance.custom_notice' no puede contener '-->'")
        return self


class AppConfig(BaseModel):
    """Root model of config.yaml."""

    model_config = {"extra": "forbid"}

    version: str = "1.0"
    llm: LLMConfig
    curador: str | None = None  # default verifier slug for ``oc verify``
    compliance: ComplianceConfig = Field(default_factory=ComplianceConfig)

    @field_validator("compliance", mode="before")
    @classmethod
    def compliance_vacio_a_default(cls, valor: object) -> object:
        return ComplianceConfig() if valor is None else valor


def crear_config(ruta: str) -> Path:
    """Write the default nested ``config.yaml`` under ``ruta``."""
    destino = Path(ruta) / CONFIG_FILENAME
    destino.write_text(CONFIG_BASICO, encoding="utf-8")
    return destino


def load_config(ruta: str = ".") -> AppConfig:
    """Load and validate ``config.yaml``; raise a clear, actionable error."""
    archivo = Path(ruta) / CONFIG_FILENAME
    if not archivo.is_file():
        raise FileNotFoundError(
            f"No se encontró '{CONFIG_FILENAME}' en '{Path(ruta).resolve()}'. "
            "Ejecuta 'oc init' y luego 'oc setup' para configurarlo."
        )

    datos = yaml.safe_load(archivo.read_text(encoding="utf-8")) or {}
    try:
        return AppConfig.model_validate(datos)
    except ValidationError as exc:
        detalle = " ".join(str(exc).split())
        raise ValueError(f"'{CONFIG_FILENAME}' inválido: {detalle}") from exc

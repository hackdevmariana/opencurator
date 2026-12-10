# Data Model Specification

This document defines the complete data model for OpenCurator. All Pydantic schemas must strictly follow this specification.

## Core Principles

1. **Markdown is truth**: Documents live as Markdown files with YAML frontmatter
2. **Git is history**: Version control tracks changes
3. **SQLite is operational state**: Jobs, logs, dependencies (never document content)
4. **LLMs propose, code validates**: AI suggests metadata, Pydantic enforces structure

## Schema Overview

```text
DocumentoMetadata (root)
│
├── Identity
│   ├── id (slug)
│   ├── titulo
│   ├── tipo (enum)
│   └── version_esquema
│
├── Dates
│   ├── fecha_creacion (datetime with timezone)
│   └── fecha_modificacion (datetime with timezone)
│
├── Provenance
│   └── fuentes[] (list of FuenteItem)
│
├── Dependencies
│   └── basado_en[] (list of internal document references)
│
├── Processing & Generation
│   ├── procesamiento (ProcesamientoMetadata)
│   └── generacion (GeneracionMetadata)
│
├── Classification
│   ├── tags[] (controlled vocabulary)
│   ├── resumen (optional semantic summary)
│   ├── conceptos[] (original form; slug is only the grouping key)
│   └── relaciones[] (list of RelacionMetadata)
│
├── Notes
│   └── notas[] (list of Nota)
│
├── Governance
│   ├── revision (RevisionMetadata)
│   └── vigencia (VigenciaMetadata)
│
├── Specialized (optional)
│   ├── argumento (ArgumentoMetadata)
│   └── perfil (PerfilMetadata)
│
└── Integrity
    └── hash_cuerpo (SHA-256 of body)
```

## Enums

### EstadoRevision
```python
Literal["borrador", "pendiente_revision", "verificado", "rechazado"]
```

### TipoDocumento
```python
Literal[
    "fuente",
    "sintesis",
    "glosario",
    "faq",
    "indice",
    "procedimiento",
    "argumento",
    "mapa_conceptual",
    "perfil"
]
```

### TipoFuenteItem
```python
Literal[
    "pdf",
    "url",
    "libro",
    "capitulo_libro",
    "articulo_academico",
    "transcripcion",
    "manual",
    "entrevista",
    "audio",
    "video",
    "documento_manual",
    "api"
]
```

### HerramientaConversion
```python
Literal["markitdown", "marker", "trafilatura", "whisper", "manual"]
```

## Submodels

### FuenteItem
Represents an external bibliographic or documentary source.

```python
class FuenteItem(BaseModel):
    model_config = {"extra": "forbid"}

    id: str  # e.g., "fuente-vitoria-001"
    tipo: TipoFuenteItem
    
    # Common fields
    titulo: Optional[str] = None
    autor: Optional[List[str]] = None
    fecha_publicacion_original: Optional[str] = None  # Flexible: YYYY, YYYY-MM, YYYY-MM-DD
    fecha_publicacion_edicion: Optional[str] = None
    licencia: Optional[str] = None
    
    # Type-specific fields
    archivo_original: Optional[str] = None  # Required for pdf, audio, video
    hash_original: Optional[str] = None
    url: Optional[str] = None  # Required for url
    fecha_consulta: Optional[date] = None
    editorial: Optional[str] = None
    ciudad: Optional[str] = None
    edicion: Optional[str] = None
    traductor: Optional[str] = None
    isbn: Optional[str] = None
    paginas_citadas: Optional[str] = None
    duracion: Optional[str] = None  # For audio/video

    @field_validator("id")
    @classmethod
    def validar_id(cls, v: str) -> str:
        if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", v):
            raise ValueError("ID must be a valid slug (lowercase, numbers, hyphens)")
        return v

    @field_validator("hash_original")
    @classmethod
    def validar_hash_original(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.match(r"^sha256:[a-f0-9]{64}$", v):
            raise ValueError(f"Invalid hash format: '{v}'. Must be 'sha256:<64 hex chars>'")
        return v

    @field_validator("fecha_publicacion_original", "fecha_publicacion_edicion", mode="before")
    @classmethod
    def validar_fecha_flexible(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = str(v)
        # Strict format: YYYY, YYYY-MM (01-12) or YYYY-MM-DD (day 01-31)
        patron = r"^\d{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?$"
        if not re.match(patron, s):
            raise ValueError(f"Invalid date format: '{s}'. Use YYYY, YYYY-MM, or YYYY-MM-DD")
        # Reject impossible calendar dates (e.g., 2026-02-31)
        if len(s) == 10:
            try:
                date(int(s[:4]), int(s[5:7]), int(s[8:10]))
            except ValueError:
                raise ValueError(f"Invalid calendar date: '{s}'") from None
        return s

    @model_validator(mode="after")
    def validar_por_tipo(self):
        # PDF/audio/video require archivo_original
        if self.tipo in ("pdf", "audio", "video") and not self.archivo_original:
            raise ValueError(f"Fuente '{self.id}' ({self.tipo}) requiere 'archivo_original'")
        # URL requires url
        if self.tipo == "url" and not self.url:
            raise ValueError(f"Fuente '{self.id}' (url) requiere 'url'")
        # Books/chapters/articles require titulo and autor
        if self.tipo in ("libro", "capitulo_libro", "articulo_academico"):
            if not self.titulo or not self.autor:
                raise ValueError(f"Fuente '{self.id}' ({self.tipo}) requiere 'titulo' y 'autor'")
        return self
```

### ProcesamientoMetadata
Technical details of document conversion.

```python
class ProcesamientoMetadata(BaseModel):
    model_config = {"extra": "forbid"}

    herramienta: HerramientaConversion
    version_herramienta: Optional[str] = None
    fecha_conversion: datetime  # ISO 8601 with timezone
    palabras_estimadas: Optional[int] = None
```

### GeneracionMetadata
Traceability of LLM generation.

```python
class GeneracionMetadata(BaseModel):
    model_config = {"extra": "forbid"}

    proveedor: Optional[str] = None  # "ollama", "openrouter", "manual"
    modelo: Optional[str] = None
    fecha: Optional[datetime] = None
    prompt_id: Optional[str] = None
    prompt_version: Optional[str] = None
    parametros: Optional[Dict[str, Any]] = None  # e.g., {"temperature": 0.2}
    tokens_entrada: Optional[int] = None
    tokens_salida: Optional[int] = None
    coste_estimado_eur: Optional[float] = None
```

### RevisionMetadata
Governance and approval state.

```python
class RevisionMetadata(BaseModel):
    model_config = {"extra": "forbid"}

    estado: EstadoRevision = "borrador"
    revisado_por: Optional[str] = None
    fecha_revision: Optional[datetime] = None
    aprobado_por: Optional[str] = None
    fecha_aprobacion: Optional[datetime] = None
    hash_aprobado: Optional[str] = None  # SHA-256 of approved content + metadata
    notas: Optional[str] = None

    @field_validator("hash_aprobado")
    @classmethod
    def validar_hash_aprobado(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.match(r"^sha256:[a-f0-9]{64}$", v):
            raise ValueError(f"Invalid hash format: '{v}'. Must be 'sha256:<64 hex chars>'")
        return v
```

**Note:** `hash_aprobado` is validated inside `RevisionMetadata` itself (self-contained
SHA-256 check). Pydantic v2 `field_validator` does not support dotted paths such as
`"revision.hash_aprobado"` on the root model.

### VigenciaMetadata
Temporal validity state, plus an optional verification trace.

```python
class VigenciaMetadata(BaseModel):
    model_config = {"extra": "forbid"}

    estado: Literal["vigente", "requiere_revision", "obsoleto"] = "vigente"
    fecha_revision_recomendada: Optional[date] = None
    motivo: Optional[str] = None

    # Verification trace (all optional; absent on legacy documents)
    fecha_verificacion: Optional[datetime] = None
    verificado_por: Optional[str] = None  # Non-empty when present
    fuente_verificacion: Optional[str] = None
    nivel_confianza: Optional[Literal["alto", "medio", "bajo", "sin_verificar"]] = None
    caduca_en: Optional[datetime] = None
```

Cross-field rule: a block with any tracing field and `estado="vigente"`
requires `fecha_verificacion`. Legacy blocks (`{estado: vigente}` only) keep
validating unchanged; `obsoleto`/`requiere_revision` preserve their tracing
context without a date. `oc verify` writes this trace; `oc check-vigencia`
lists documents past the threshold (default 180 days) or with an expired
`caduca_en`.

### RelacionMetadata
Typed relationships between documents.

```python
class RelacionMetadata(BaseModel):
    model_config = {"extra": "forbid"}

    destino: str  # Document ID
    tipo: str  # e.g., "relacionado_con", "parte_de", "contradice"
    estado: Literal["sugerida", "confirmada", "rechazada"] = "sugerida"
    justificacion: Optional[str] = None
    origen: Literal["humano", "ia", "sistema"] = "ia"
```

### Nota
A short annotation attached to a document. Notes are stored in the document's
own frontmatter so they travel and version with the file.

```python
class Nota(BaseModel):
    model_config = {"extra": "forbid"}

    fecha: str  # ISO 8601 UTC timestamp
    contenido: str  # Non-empty
```

### ArgumentoMetadata (optional)
For dialectical documents following scholastic structure.

```python
class ArgumentoMetadata(BaseModel):
    premisa_central: str
    marco: Optional[str] = None
```

### PerfilMetadata (optional)
For entity profiles (persons, organizations, concepts).

```python
class PerfilMetadata(BaseModel):
    tipo_entidad: Literal["persona", "organizacion", "concepto", "obra", "lugar", "evento"]
    nombre_canonico: str
    alias: Optional[List[str]] = None
    identificadores_externos: Optional[List[str]] = None
```

## Root Model: DocumentoMetadata

```python
class DocumentoMetadata(BaseModel):
    model_config = {"extra": "forbid"}
    
    # Identity
    id: str  # Slug: lowercase, numbers, hyphens only
    titulo: str
    tipo: TipoDocumento
    version_esquema: str = "1.0"
    
    # Dates
    fecha_creacion: datetime  # ISO 8601 with timezone
    fecha_modificacion: datetime
    
    # Provenance
    fuentes: List[FuenteItem] = Field(..., min_length=1)
    
    # Dependencies
    basado_en: List[Dict[str, str]] = Field(default_factory=list)
    # Each item: {"documento_id": "slug", "hash_cuerpo": "sha256:..."}
    
    # Processing & Generation
    procesamiento: Optional[ProcesamientoMetadata] = None
    generacion: Optional[GeneracionMetadata] = None
    
    # Classification
    tags: List[str] = Field(default_factory=list)
    resumen: Optional[str] = None  # Semantic summary proposed by the LLM
    autor: Optional[List[str]] = None  # Authors extracted at document level
    conceptos: List[str] = Field(default_factory=list)
    relaciones: List[RelacionMetadata] = Field(default_factory=list)

    # Notes
    notas: List[Nota] = Field(default_factory=list)

    # Specialized (only one should be present based on tipo)
    argumento: Optional[ArgumentoMetadata] = None
    perfil: Optional[PerfilMetadata] = None
    
    # Governance
    revision: RevisionMetadata = Field(default_factory=RevisionMetadata)
    vigencia: VigenciaMetadata = Field(default_factory=VigenciaMetadata)
    
    # Integrity
    hash_cuerpo: Optional[str] = None  # SHA-256 of Markdown body (without frontmatter)
    
    # Validators
    @field_validator("id")
    @classmethod
    def validar_slug(cls, v: str) -> str:
        if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", v):
            raise ValueError("ID must be a valid slug (lowercase, numbers, hyphens)")
        return v
    
    @field_validator("hash_cuerpo", "fuentes.*.hash_original", "revision.hash_aprobado")
    @classmethod
    def validar_hash(cls, v: Optional[str]) -> Optional[str]:
        if v and not re.match(r"^sha256:[a-f0-9]{64}$", v):
            raise ValueError(f"Invalid hash format: '{v}'. Must be 'sha256:<64 hex chars>'")
        return v
    
    @model_validator(mode="after")
    def validar_estado_verificado(self):
        if self.revision.estado == "verificado":
            if not self.hash_cuerpo:
                raise ValueError("A verified document must have 'hash_cuerpo'")
            if not self.revision.hash_aprobado:
                raise ValueError("A verified document must have 'revision.hash_aprobado'")
            if not self.revision.aprobado_por:
                raise ValueError("A verified document must have 'revision.aprobado_por'")
        return self
    
    # Helper methods
    def to_frontmatter(self) -> str:
        data = self.model_dump(exclude_none=True, mode="json")
        return f"---\n{yaml.safe_dump(data, sort_keys=False, allow_unicode=True, default_flow_style=False)}---\n"
    
    def to_markdown(self, cuerpo: str) -> str:
        return f"{self.to_frontmatter()}\n\n# {self.titulo}\n\n{cuerpo}"
    
    @staticmethod
    def generar_id(titulo: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", titulo.lower()).strip("-")[:60]
    
    @staticmethod
    def calcular_hash(texto: str) -> str:
        return "sha256:" + hashlib.sha256(texto.strip().encode("utf-8")).hexdigest()
```

## Validation Rules

### Pydantic Level (Single Document)
1. Reject unknown fields (`extra="forbid"`) — applies to every model: `DocumentoMetadata`, `FuenteItem`, `RelacionMetadata`, `RevisionMetadata`, `VigenciaMetadata`, `ProcesamientoMetadata` and `GeneracionMetadata`
2. IDs must be valid slugs — validated on `DocumentoMetadata.id` and `FuenteItem.id`
3. Hashes must match SHA-256 format — `hash_original` is validated inside `FuenteItem`; `hash_aprobado` is validated inside `RevisionMetadata`
4. Verified documents require `hash_cuerpo`, `hash_aprobado`, and `aprobado_por`
5. FuenteItem fields validated by type (`validar_por_tipo`)
6. Flexible dates (YYYY, YYYY-MM, YYYY-MM-DD) — validated on `FuenteItem.fecha_publicacion_original` and `FuenteItem.fecha_publicacion_edicion`: month 01-12, day 01-31, and complete dates must be real calendar dates

### Wiki Level (Cross-Document)
1. All IDs must be unique across the wiki
2. Relationship destinations must reference existing documents
3. Tags must exist in `_meta/taxonomy.yaml` (or be marked as pending)
4. `basado_en` references must point to existing documents
5. No circular dependencies in `basado_en`

## Example: Valid Document (Fuente)

```yaml
---
version_esquema: "1.0"
id: escuela-salamanca
titulo: "La Escuela de Salamanca"
tipo: fuente

fecha_creacion: "2026-12-04T10:30:00+01:00"
fecha_modificacion: "2026-12-04T10:30:00+01:00"

fuentes:
  - id: fuente-libro-vitoria-001
    tipo: libro
    titulo: "Relectio de Indis"
    autor:
      - "Francisco de Vitoria"
    fecha_publicacion_original: "1539"
    fecha_publicacion_edicion: "2017"
    editorial: "Editorial de ejemplo"
    ciudad: "Madrid"
    edicion: "Segunda edición"
    isbn: "9780000000000"
    paginas_citadas: "45-52"

basado_en: []

procesamiento:
  herramienta: marker
  version_herramienta: "1.2.0"
  fecha_conversion: "2026-12-04T10:30:00+01:00"

generacion:
  proveedor: ollama
  modelo: qwen3
  fecha: "2026-12-04T10:35:00+01:00"
  prompt_id: metadata-extractor
  prompt_version: "2.0"

tags:
  - historia
  - filosofia-politica

autor:
  - "Friedrich A. Hayek"

conceptos:
  - derecho natural
  - escolástica

relaciones:
  - destino: segunda-escolastica
    tipo: relacionado_con
    estado: sugerida
    justificacion: "Posible relación histórica y doctrinal."
    origen: ia

revision:
  estado: pendiente_revision
  revisado_por: null
  fecha_revision: null
  aprobado_por: null
  fecha_aprobacion: null
  hash_aprobado: null
  notas: null

vigencia:
  estado: vigente
  fecha_revision_recomendada: null
  motivo: null

hash_cuerpo: "sha256:abc123..."
---

# La Escuela de Salamanca

Contenido del documento...
```

## Example: Valid Document (Síntesis)

```yaml
---
version_esquema: "1.0"
id: sintesis-derecho-natural
titulo: "Síntesis sobre el derecho natural en la Escuela de Salamanca"
tipo: sintesis

fecha_creacion: "2026-12-05T09:00:00+01:00"
fecha_modificacion: "2026-12-05T09:00:00+01:00"

fuentes:
  - id: fuente-libro-vitoria-001
    tipo: libro
    titulo: "Relectio de Indis"
    autor:
      - "Francisco de Vitoria"
    fecha_publicacion_original: "1539"

basado_en:
  - documento_id: escuela-salamanca
    hash_cuerpo: "sha256:def456..."

generacion:
  proveedor: openrouter
  modelo: deepseek/deepseek-chat-v3
  fecha: "2026-12-05T09:05:00+01:00"
  prompt_id: synthesis-generator
  prompt_version: "1.0"

tags:
  - derecho-natural
  - escolastica

autor:
  - "Francisco de Vitoria"

conceptos:
  - ley natural
  - derechos humanos

relaciones: []

revision:
  estado: borrador

vigencia:
  estado: vigente

hash_cuerpo: "sha256:ghi789..."
---

# Síntesis sobre el derecho natural...

Contenido...
```

## Design Decisions

### Why flexible dates?
Many historical sources only specify year (e.g., "1539") or year-month. Forcing `YYYY-MM-DD` invents precision we don't have.

### Why dual hash?
- `hash_cuerpo`: Integrity of the Markdown body only
- `revision.hash_aprobado`: Integrity of body + semantic metadata at approval time

This detects changes to tags, relationships, or sources that would invalidate approval.

### Why separate revision and vigencia?
A document can be correctly verified but later become obsolete due to external changes (e.g., new regulations). These are independent concerns.

### Why FuenteItem as a list?
A synthesis document may cite multiple external sources. Each source is self-contained and reusable across documents.

### Why basado_en with hashes?
Tracks which exact version of internal documents was used to create a synthesis. Detects when a source document changes after a synthesis was created.

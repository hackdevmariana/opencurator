# OpenCurator

Hace falta crear una descripción. 

## Decisiones cerradas

Y añadir de forma explícita en la documentación las siguientes decisiones:

| Cuestión | Decisión |
|---|---|
| Nombre del proyecto | OpenCurator |
| Comando CLI | `oc` |
| Formato documental | Markdown con YAML Frontmatter |
| Validación | Pydantic v2 |
| Identificador | Slug estable |
| Fechas | ISO 8601 |
| Fuentes externas | Entidades bibliográficas con identificador propio |
| Documentos derivados | Referencias a otros documentos mediante `basado_en` |
| Relaciones | Lista de relaciones tipadas y con estado |
| Etiquetas | Vocabulario controlado |
| Revisión | Estado separado de la vigencia |
| Integridad | Hash SHA-256 del cuerpo Markdown |
| Historial | Git obligatorio |
| Estado operativo | SQLite |
| Generación | Metadatos de proveedor, modelo y prompt |
| Argumentos | Tipo documental específico |
| Perfiles | Tipo documental específico, con clase de entidad |


Hay tres decisiones especialmente importantes.

### A. Diferenciar fuentes bibliográficas y documentos de la Wiki

No son lo mismo.

Una fuente bibliográfica es, por ejemplo, un libro de Francisco de Vitoria.

Un documento de la Wiki puede ser una síntesis sobre la Escuela de Salamanca que utiliza ese libro junto con otros cuatro documentos.

Por tanto:

- fuentes: referencias a fuentes externas.
- basado_en: documentos internos de la Wiki utilizados para elaborar el documento actual.

Así evitamos mezclar la bibliografía con las dependencias entre documentos.

### B. Separar revisión y vigencia

Un documento puede estar verificado y, posteriormente, quedar obsoleto.

Por tanto, no utilizaría obsoleto como estado de revisión.

Tendremos dos dimensiones:

- revision.estado: borrador, pendiente, verificado o rechazado.
- vigencia.estado: vigente, requiere revisión u obsoleto.

### C. Las relaciones serán objetos, no simples listas de identificadores

En lugar de:

```yaml
relacionado_con:
  confirmados: []
  sugeridos: []
  rechazados: []
```

Podemos utilizar:

```yaml
relaciones:
  - destino: escuela-de-salamanca
    tipo: relacionado_con
    estado: confirmada
    justificacion: "Comparte contexto histórico y doctrinal."
```

Esto nos permitirá ampliar el grafo sin cambiar el esquema cada vez que aparezca una nueva clase de relación.

## Funcionalidades

Su valor debería estar en integrar el proceso de ingesta de una Wiki LLM  en un proceso coherente:

> Capturar → normalizar → enriquecer → validar → revisar → aprobar → mantener.

Y, sobre todo, hacerlo conservando la procedencia y el historial de cada pieza de conocimiento.

Eso nos permitirá construir una Wiki LLM que no sea solamente una colección de documentos generados por IA, sino una base de conocimiento que podamos inspeccionar, auditar y mantener.

## Estructura del proyecto

Podemos construir un núcleo independiente que pudiese utilizarse desde tres sitios:

- CLI: para ejecutar operaciones manuales y procesos batch.
- FastAPI: para exponer las operaciones mediante una API.
- Scheduler: para ejecutar tareas programadas, nocturnas o bajo demanda.
Una arquitectura posible:

```txt
wiki-engine/
│
├── core/
│   ├── ingestion/
│   ├── conversion/
│   ├── metadata/
│   ├── generation/
│   ├── relations/
│   ├── validation/
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── documento.py
│   │   ├── fuente.py
│   │   └── enums.py
│   └── embeddings/
│
├── cli/
│
├── api/
│   └── main.py
│
├── scheduler/
│
├── templates/
│
├── config/
│
└── tests/
```

El principio sería sencillo:

> El CLI, la API y el scheduler llaman a las mismas funciones del núcleo.

Así podremos probar el motor sin interfaz, automatizarlo y, más adelante, cambiar el frontend sin reescribir la aplicación.

No debemos perder nunca la relación entre el documento original y el Markdown generado.

Por eso, cada documento debería conservar información de procedencia:

```yaml
---
id: doc-0001
titulo: "La Escuela de Salamanca"
tipo: fuente
estado: pendiente_revision
hash_contenido: "sha256:abc123..." # Hash del cuerpo del Markdown. Si un humano lo edita, esto cambia y fuerza una re-revisión.

fuente:
  tipo: pdf
  archivo_original: "escuela_salamanca.pdf"
  url: null
  fecha_captura: 2026-12-03
  hash_original: "..."

procesamiento:
  herramienta: marker
  fecha_conversion: 2026-12-03

generacion:
  proveedor: "ollama"
  modelo: "qwen2.5:7b"
  fecha: "2026-12-03"
  prompt_version: "metadata-extractor-v2"

fecha_publicacion: null
fecha_ultima_revision: null

tags:
  - historia
  - filosofia

relacionado_con: []
---
``` 

Los campos concretos los iremos refinando, pero conviene diseñar desde el principio un esquema de metadatos coherente. Si cada generador inventa sus propios campos, acabaremos con una Wiki difícil de consultar y mantener.

También distinguiría claramente:

- Fecha de publicación: cuándo se publicó la fuente original.
- Fecha de captura: cuándo la incorporamos a nuestra Wiki.
- Fecha de conversión: cuándo se transformó.
- Fecha de revisión: cuándo una persona comprobó su contenido.

Parecen detalles pequeños, pero son importantes para la trazabilidad.

## Stack

Stack principal:

- CLI: Python 
- Backend: FastAPI + SQLite. Es ligero, portable, y se convierte en MCP fácilmente.
- Frontend: Lovable para prototipar rápido la interfaz React/TypeScript.

Los ficheros Markdown serán la base de conocimiento; SQLite será el registro operativo de la herramienta.

No almacenaría el contenido principal de la Wiki exclusivamente en la base de datos.

Podemos empezar con Lovable para el MVP (validar que la idea funciona), y si vemos que la herramienta tiene potencial real, migrar a Nuxt para la versión definitiva.

Stack propuesto:

| Componente | Tecnología | Motivo |
|---|---|---|
| Lenguaje | Python | Ecosistema de IA, documentos y automatización |
| Núcleo | Python | Independiente de cualquier interfaz |
| CLI | Typer | CLI clara y extensible |
| Backend | FastAPI | API ligera y fácil de ampliar |
| Base de datos | SQLite | Suficiente para el MVP |
| Validación YAML | Pydantic | Esquemas y validación estructurada |
| Conversión PDF | MarkItDown / Marker | Dos alternativas que podremos evaluar |
| Conversión web | Trafilatura | Extracción de contenido web |
| LLM local | Ollama | Generación local |
| LLM remoto | OpenRouter | Acceso a diferentes modelos |
| Frontend inicial | Lovable | Validar rápidamente la experiencia |
| Frontend posterior | Nuxt o React | Si necesitamos una aplicación más completa |

## Funcionalidades del MVP

- Crear estructura de carpetas de la Wiki.
- Convertir PDFs a Markdown (usando MarkItDown o Marker).
- Hacer scraping de URLs y convertir a Markdown.
- Generar cabeceras YAML automáticamente (puede ser con código o vía OpenRouter + Qwen/DeepSeek).
- Generar resúmenes.
- Extraer conceptos y entidades.
- Proponer etiquetas.
- Sugerir relaciones entre documentos.
- Generar glosarios.
- Generar preguntas frecuentes.
- Crear índices temáticos.
- Detectar posibles contradicciones.
- Generar embeddings.
- Crear ficheros derivados vacíos (glosarios, FAQs, índices) con su YAML.
- Listar ficheros pendientes de revisión.
- Detección de documentos sin fuente.
- Detección de YAML inválido.
- Detección de etiquetas duplicadas o inconsistentes.
- Detección de enlaces rotos.
- Detección de documentos huérfanos.
- Identificación de síntesis sin referencias suficientes.
- Detección de fuentes modificadas o desactualizadas.
- Revisión de documentos pendientes.
- Detección de posibles contradicciones.
- Crear grafo de conocimiento. Cada YAML podría tener:

```yaml
relacionado_con:
  - escuela-de-salamanca
  - siglo-de-oro
```

Y la herramienta podría sugerir:

```yaml
relacionado_con
```
automáticamente.

Una relación sugerida por una IA no debe confundirse con una relación confirmada.

Por ejemplo:

```yaml
relacionado_con:
  confirmados:
    - escuela-de-salamanca

  sugeridos:
    - segunda-escolastica
    - derecho-natural
```

O, si preferimos mantenerlo más sencillo, podríamos utilizar un campo adicional:

```yaml
relaciones_pendientes_revision:
  - segunda-escolastica
```

O:

```yaml
relaciones:
  confirmadas:
  sugeridas:
  rechazadas:
```

Quizá sea mejor que campos separados porque agrupa la semántica.

Esto permitirá que la herramienta sugiera conexiones sin convertir automáticamente sus inferencias en conocimiento validado.

También distinguiría entre tres tipos de documentos:

1. Fuentes: documentos capturados y transformados.
2. Síntesis: documentos elaborados a partir de varias fuentes.
3. Documentos auxiliares: índices, glosarios, FAQs y mapas conceptuales.

Es importante que una FAQ generada no parezca una fuente primaria. Debe poder rastrearse hasta los documentos que la sustentan.

## Significado de las fechas

Responden preguntas diferentes:

fecha_publicacion -> ¿Cuándo nació el conocimiento?

fecha_captura -> ¿Cuándo lo conocimos nosotros?

fecha_conversion -> ¿Cuándo lo procesamos?

fecha_revision -> ¿Cuándo un humano lo aprobó?

Son conceptos completamente distintos.

## Explainability

Cada documento derivado debería explicar:

```YAML
basado_en:
- doc-001
- doc-017
- doc-042
```

y opcionalmente:

```YAML
cobertura_fuentes: 87%
```

Porque cuando se genere:

```YAML
faq
```

o

```YAML
glosario
```

Poder responder:

¿De dónde sale esto?

## Comandos CLI

```txt
# Crear una Wiki
oc init mi-wiki

# Incorporar un PDF
oc ingest pdf documento.pdf

# Incorporar una URL
oc ingest url https://ejemplo.com/articulo

# Validar metadatos
oc validate

# Detectar duplicados
oc duplicates

# Generar resúmenes pendientes
oc generate summaries

# Generar glosario
oc generate glossary

# Sugerir relaciones
oc generate relations

# Mostrar documentos pendientes
oc review pending

# Ejecutar tareas pendientes
oc jobs run
```

## Primero CLI, luego FastAPI

Esto tiene varias ventajas:

- Podemos desarrollar y probar cada funcionalidad de manera aislada.
- Podemos automatizarlo con cron.
- Podemos utilizarlo desde scripts Python.
- Podemos conectarlo después a FastAPI.
- Podemos convertir algunas operaciones en herramientas MCP.
Y una ventaja adicional: la herramienta será útil incluso sin frontend.

No construiría un MCP desde el primer día. Primero haría que las operaciones del CLI estuviesen bien definidas y fuesen estables. Después podríamos exponerlas como herramientas MCP sin duplicar la lógica.

## Modelos locales

¿Incluirías algún tipo de llamada (CLI o desde FastAPI a Ollama en local) para que fuera generando documentos? 

Y seleccionar desde YAML:

```yaml
llm:
  default_provider: ollama

  providers:
    ollama:
      enabled: true
      model: qwen3
      base_url: http://localhost:11434

    openrouter:
      enabled: true
      model: deepseek/...
      api_key_env: OPENROUTER_API_KEY

generation:
  enabled: true
  max_retries: 3
  
tasks:
  summary:
    provider: ollama

  glossary:
    provider: ollama

  complex_synthesis:
    provider: openrouter
```

También añadiría una característica importante: registrar qué modelo generó cada documento derivado. Al menos, como borrador o información para el que cura la información.

Por ejemplo:

```yaml
generacion:
  proveedor: ollama
  modelo: qwen3
  fecha: 2026-12-03
  prompt_version: glossary-v1
  fuentes:
    - doc-0001
    - doc-0002
```

¿Lo harías con cron para aprovechar las noches y que no consumiera recursos computacionales en horario de trabajo? Lo digo porque una Wiki LLM tiene muchas tareas batch.

Por ejemplo, durante el día, sólo:

- capturar PDFs
- capturar URLs

Por la noche, con cron, por ejemplo, a las 02:00, generar:

- FAQ
- glosarios
- enlaces
- embeddings
- resúmenes

Así aprovechamos recursos ociosos.

## Uso de SQLite

Es importante trabajar con dos conceptos:

Idempotencia: ejecutar dos veces la misma tarea no debe generar documentos duplicados ni resultados inconsistentes.

Dependencias: una FAQ no puede generarse correctamente si todavía no existe la síntesis de la que depende.

Por ejemplo:

```txt
Ingesta
  │
  ▼
Conversión
  │
  ▼
Metadatos
  │
  ▼
Validación
  │
  ├─────────────┐
  ▼             ▼
Resumen       Embeddings
  │
  ▼
Conceptos
  │
  ▼
Glosario
  │
  ▼
FAQ
```

No todas las tareas tienen que ejecutarse en ese orden, pero sí necesitamos poder declarar dependencias.

Para el MVP, SQLite con una tabla de trabajos es suficiente. No incorporaría Celery, Redis ni otros sistemas de colas todavía.

SQLite no guarda contenido, sólo:

```txt
jobs
logs
estado
cache
dependencias
```

La base documental debe seguir siendo Markdown.

## Roadmap

El primer MVP debería poder:

1. Crear una Wiki.
2. Incorporar un PDF.
3. Incorporar una URL.
4. Convertirlos a Markdown.
5. Generar metadatos YAML.
6. Validar los documentos.
7. Detectar duplicados básicos.
8. Registrar los documentos pendientes.
9. Ejecutar una tarea de generación con Ollama.
10. Registrar los trabajos y sus resultados.

Y todo ello desde CLI.

Criterio para dar por terminada esta fase: poder incorporar veinte o treinta documentos de prueba, sin perder las fuentes originales, con metadatos consistentes y con trazabilidad de las operaciones.

Después añadir FastAPI y un frontend básico. No antes de tener el motor funcionando.

##  schemas.py

```py
"""
Esquema de metadatos para KBintake (Wiki LLM).
Requiere: pydantic>=2.0, pyyaml
"""
from datetime import date, datetime
from typing import Literal, Optional, List
import re
import hashlib
import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

# --- Enums ---
EstadoRevision = Literal["borrador", "pendiente_revision", "verificado", "obsoleto", "rechazado"]
TipoDocumento = Literal["fuente", "sintesis", "glosario", "faq", "indice", "procedimiento", "argumento", "mapa_conceptual", "perfil"]
TipoFuenteItem = Literal["pdf", "url", "libro", "capitulo_libro", "articulo_academico", "transcripcion", "manual", "entrevista"]
HerramientaConversion = Literal["markitdown", "marker", "trafilatura", "whisper", "manual"]

class FuenteItem(BaseModel):
    """Una fuente individual. Cada instancia se valida según su tipo."""
    id: str = Field(..., description="Identificador único de la fuente, ej: 'f-001'")
    tipo: TipoFuenteItem
    
    # Campos generales
    titulo: Optional[str] = None
    autor: Optional[str] = None
    fecha_publicacion: Optional[date] = None
    licencia: Optional[str] = None
    
    # Específicos por tipo
    archivo_original: Optional[str] = None
    hash_original: Optional[str] = None
    url: Optional[str] = None
    fecha_consulta: Optional[date] = None
    editorial: Optional[str] = None
    anio_edicion: Optional[str] = None
    edicion: Optional[str] = None
    traductor: Optional[str] = None
    isbn: Optional[str] = None
    paginas_citadas: Optional[str] = None

    @model_validator(mode="after")
    def validar_por_tipo(self):
        if self.tipo == "pdf" and not self.archivo_original:
            raise ValueError(f"Fuente '{self.id}' (pdf) requiere 'archivo_original'")
        if self.tipo == "url" and not self.url:
            raise ValueError(f"Fuente '{self.id}' (url) requiere 'url'")
        if self.tipo in ("libro", "capitulo_libro", "articulo_academico"):
            if not self.titulo or not self.autor:
                raise ValueError(f"Fuente '{self.id}' ({self.tipo}) requiere 'titulo' y 'autor'")
        return self

class ProcesamientoMetadata(BaseModel):
    herramienta: HerramientaConversion
    fecha_conversion: date
    version_herramienta: Optional[str] = None
    palabras_estimadas: Optional[int] = None

class GeneracionMetadata(BaseModel):
    proveedor: Optional[str] = None
    modelo: Optional[str] = None
    fecha: Optional[date] = None
    prompt_version: Optional[str] = None
    coste_estimado_eur: Optional[float] = None

class RevisionMetadata(BaseModel):
    estado: EstadoRevision = "borrador"
    fecha_revision: Optional[date] = None
    aprobado_por: Optional[str] = None
    notas_revision: Optional[str] = None

class DocumentoMetadata(BaseModel):
    model_config = {"extra": "forbid"}

    # 1. Identidad del Documento Wiki
    id: str
    titulo: str
    tipo: TipoDocumento
    fecha_creacion: date
    fecha_modificacion: date
    hash_contenido: Optional[str] = None

    # 2. Fuentes (Puede ser 1 para 'fuente', o N para 'sintesis')
    fuentes: List[FuenteItem] = Field(..., min_length=1)

    # 3. Procesamiento y Generación (Trazabilidad técnica)
    procesamiento: Optional[ProcesamientoMetadata] = None
    generacion: Optional[GeneracionMetadata] = None

    # 4. Clasificación y Semántica
    tags: List[str] = Field(default_factory=list)
    resumen: Optional[str] = None
    
    # 5. Relaciones (Grafo de conocimiento)
    relacionado_con_confirmado: List[str] = Field(default_factory=list)
    relacionado_con_sugerido: List[str] = Field(default_factory=list)

    # 6. Gobierno y Revisión
    revision: RevisionMetadata = Field(default_factory=RevisionMetadata)
    version_esquema: str = "2.0"

    # --- VALIDADORES ---
    @field_validator("id")
    @classmethod
    def validar_slug(cls, v: str) -> str:
        if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", v):
            raise ValueError("ID debe ser un slug válido (minúsculas, números, guiones).")
        return v

    @field_validator("hash_contenido")
    @classmethod
    def validar_hash(cls, v: Optional[str]) -> Optional[str]:
        if v and not re.match(r"^sha256:[a-f0-9]{64}$", v):
            raise ValueError("Formato de hash inválido. Debe ser 'sha256:<64 hex chars>'")
        return v

    @model_validator(mode="after")
    def validar_estado_verificado(self):
        if self.revision.estado == "verificado" and not self.hash_contenido:
            raise ValueError("Un documento verificado debe tener 'hash_contenido' calculado.")
        if self.revision.estado == "verificado" and not self.revision.aprobado_por:
            raise ValueError("Un documento verificado debe indicar 'aprobado_por'.")
        return self

    # --- MÉTODOS ---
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

Problema de:

```py
if not self.archivo_original and not self.url:
    raise ValueError(...)
```
Esto funciona para PDFs y URLs, pero puede quedarse corto.

Si incorporamos:

- Un libro físico.
- Una transcripción.
- Una entrevista.
- Una grabación.
- Un documento creado manualmente.
- Una fuente procedente de una API.

Permitiría que el origen fuese un conjunto de referencias, no necesariamente un único archivo o URL.

Por ejemplo:

```py
fuentes:
  - tipo: pdf
    archivo: "documento.pdf"
    hash: "sha256:..."

  - tipo: url
    url: "https://ejemplo.com"
```

Otro problema es que si usamos para todos los documentos algo como:

```yaml
fecha_publicacion:
fecha_ultima_revision:
vigente_desde:
vigente_hasta:
```

Un documento derivado puede tener una fecha de creación distinta a la fecha de publicación de sus fuentes.

Y un documento puede sintetizar información procedente de cinco libros publicados en fechas diferentes.

Por eso, deberíamos separar:

**Metadatos del documento Wiki:**

```yaml
id: escuela-salamanca
titulo: Escuela de Salamanca
tipo: sintesis
estado: pendiente_revision
fecha_creacion: 2026-12-03
fecha_modificacion: 2026-12-03
```

**Metadatos de las fuentes:**

```yaml
fuentes:
  - id: fuente-001
    tipo: libro
    titulo: "..."
    autor: "..."
    fecha_publicacion: 1954

  - id: fuente-002
    tipo: pdf
    titulo: "..."
    fecha_publicacion: 1998
```

**Metadatos de revisión:**

```yaml
revision:
  estado: pendiente
  fecha_revision: null
  aprobado_por: null
```

Esto hará que el esquema sea más coherente cuando tengamos documentos derivados de múltiples fuentes.

Ejemplo de uso: crear un documento tras ingerir un PDF

```py
from datetime import date

# 1. Supongamos que ya tenemos el texto extraído con MarkItDown
cuerpo_markdown = "# Introducción\n\nLa Escuela de Salamanca fue..."

# 2. Un LLM (vía OpenRouter) nos devuelve estos metadatos en JSON
propuesta_llm = {
    "titulo": "La Escuela de Salamanca y el derecho natural",
    "tipo": "fuente",
    "tags": ["historia", "filosofia", "derecho"],
    "resumen": "Análisis del pensamiento de la Escuela de Salamanca...",
    "fecha_publicacion": "1550-01-01",
}

# 3. El código completa los campos que NO debe decidir el modelo
doc = DocumentoMetadata(
    id=DocumentoMetadata.generar_id(propuesta_llm["titulo"]),
    titulo=propuesta_llm["titulo"],
    tipo=propuesta_llm["tipo"],
    estado="pendiente_revision",  # Siempre borrador al inicio
    hash_contenido=DocumentoMetadata.calcular_hash_contenido(cuerpo_markdown),
    fuente=FuenteMetadata(
        tipo="pdf",
        archivo_original="escuela_salamanca.pdf",
        fecha_captura=date.today(),
        hash_original=DocumentoMetadata.calcular_hash_archivo(
            "raw/escuela_salamanca.pdf"
        ),
        licencia="dominio_publico",
    ),
    procesamiento=ProcesamientoMetadata(
        herramienta="markitdown",
        fecha_conversion=date.today(),
        version_herramienta="0.1.2",
        palabras_estimadas=len(cuerpo_markdown.split()),
    ),
    generacion=GeneracionMetadata(
        proveedor="openrouter",
        modelo="deepseek/deepseek-chat-v3",
        fecha=date.today(),
        prompt_version="metadata-extractor-v2",
        tokens_entrada=4500,
        tokens_salida=320,
        coste_estimado_eur=0.002,
    ),
    tags=propuesta_llm["tags"],
    resumen=propuesta_llm["resumen"],
    fecha_publicacion=propuesta_llm.get("fecha_publicacion"),
    version_esquema="1.0",
)

# 4. Guardar como Markdown
with open("00_inbox/escuela-salamanca.md", "w", encoding="utf-8") as f:
    f.write(doc.to_markdown(cuerpo_markdown))

print("Documento creado y validado ✓")
print(doc.to_frontmatter())
```

### El esquema no debe depender del modelo LLM.

Qwen, DeepSeek o cualquier otro modelo podrán proponer información, pero nunca decidirán la estructura ni los estados de gobierno.

El flujo será:

```txt
LLM propone
    ↓
Pydantic valida
    ↓
OpenCurator normaliza
    ↓
Validador de Wiki comprueba relaciones y taxonomía
    ↓
Markdown pendiente de revisión
    ↓
Persona revisa y aprueba
    ↓
OpenCurator registra la aprobación
```

### Principios de diseño

- Cada fuente es independiente y completa. Ya no se usa archivo_original y url como validación mutuamente excluyente; cada `FuenteItem` debe poder identificarse por sí mismo.

- El tipo determina los campos obligatorios. PDF requiere `archivo_original`; URL requiere url; libro requiere titulo + autor. Se usa el `model_validator` de Pydantic para validar según el tipo.

- Cada fuente lleva un `id`. Por ejemplo `fuente-001`, para que el campo fuentes del documento pueda referenciarlo, y para localizar con precisión la fuente específica en trazabilidad y detección de conflictos.

## Qué hace qué

Aquí establecería una regla de diseño:

El código controla la estructura; el LLM propone los valores semánticos.

Por ejemplo:

| Campo | Quién lo determina |
|---|---|
| ID | Código |
| Estado | Código |
| Fecha de captura | Código |
| Hash original | Código |
| Hash del Markdown | Código |
| Herramienta de conversión | Código |
| Fecha de conversión | Código |
| Título | LLM, con posibilidad de corrección |
| Resumen | LLM |
| Tags | LLM, usando vocabulario controlado |
| Conceptos | LLM |
| Relaciones sugeridas | LLM |
| Fecha de publicación | LLM como propuesta, pendiente de verificar |
| Fecha de revisión | Sistema de revisión |

Esto evita que el modelo invente información técnica o de control.

Porque evita uno de los errores más habituales.

Mucha gente deja que el LLM genere:

```YAML
id
estado
hash
version
```

Eso es un error.

El LLM debería proponer:

```YAML
titulo
resumen
tags
conceptos
```

Nada más.

Todo lo demás debería venir del sistema.

## Vocabulario

También incorporaría una capa de vocabulario controlado para los tags. Si el modelo propone `filosofia-politica`, pero ya existe `filosofia_politica`, el sistema debería reconocer que posiblemente estamos hablando de la misma categoría.

Aquí la duda es sobre si usar regex, fuzzy matching o LLM para estas comprobaciones.

Regex es cómodo, pero es frágil. Seguramente será mejor usar una librería de fuzzy matching como `thefuzz` (antes fuzzywuzzy) o `RapidFuzz`. 
Cuando el LLM proponga el tag "filosofia-politica", el código de KBintake calcula la similitud con las claves de taxonomy.yaml. 

Si la similitud es > 85%, Kintake lo autocorrige a "filosofia_politica". Si es <= 85%, lo añade como nuevo tag pero lo marca en un log de "nuevos términos para revisar".

RapidFuzz es rápido, barato y determinista.

Y permite cambiar de "filosofia-politica" a "filosofia_politica" sin gastar tokens.

Dos ideas adicionales que incorporaría desde el principio:

1. Vocabulario controlado

No permitiría que los tags se convirtiesen en una colección de términos arbitrarios.

Tendría un archivo: 

```txt
_meta/
    taxonomy.yaml
```

Con algo parecido a:

```txt
categorias:
  historia:
    - historia_medieval
    - historia_mod erna
    - historia_contemporanea

  filosofia:
    - filosofia_politica
    - filosofia_moral
    - filosofia_del_derecho
```

La estructura concreta dependerá del tema de la Wiki, pero la herramienta debería poder sugerir etiquetas existentes antes de crear otras nuevas.

2. Historial de versiones

No confiar únicamente en el estado del YAML.

Incorporar Git como mecanismo de versionado, especialmente para las Wikis que se mantengan localmente. Git no debería ser opcional, Git debería ser obligatorio.

Así podremos conocer:

- Qué documento cambió.
- Cuándo cambió.
- Qué modificaciones se hicieron.
- Qué versión fue aprobada.
- Qué síntesis deben revisarse porque sus fuentes han cambiado.

Esto conecta directamente con la futura integración con Obsidian.

KBintake debería tener un comando `oc git commit "ingest: escuela-salamanca"`. 

Esto resuelve mágicamente el historial de versiones, el "quién cambió qué" y la posibilidad de revertir errores. 

Obsidian tiene plugins (como Obsidian-Git) que se sincronizarán perfectamente con esto.

Git debería ser obligatorio porque estamos construyendo archivos. Y Git ya resuelve:

- historial
- auditoría
- diferencias
- recuperación
- ramas

Intentar reinventar eso en SQLite sería un error.

```txt
Markdown = verdad documental
Git = verdad histórica
SQLite = estado operativo
```

Tres responsabilidades distintas.

La división de responsabilidades queda así:

| Componente | Responsabilidad |
|---|---|
| Markdown | Contenido y metadatos actuales |
| Git | Historial de cambios y recuperación |
| SQLite | Trabajos, ejecuciones, dependencias operativas y eventos |
| Pydantic | Validación estructural |
| Validador de Wiki | Validación de integridad global |
| OpenCurator | Operaciones de revisión y aprobación |

Git no resuelve mágicamente quién aprobó el conocimiento. Git registra commits y autores configurados, pero no garantiza por sí solo que una identidad sea auténtica ni que un cambio haya sido aprobado.

Por eso, la operación de aprobación será algo parecido a:

```bash
oc review approve escuela-salamanca
```

OpenCurator:

1. Comprueba el documento.
2. Calcula el hash del cuerpo.
3. Registra la identidad del aprobador.
4. Guarda la fecha de aprobación.
5. Actualiza hash_aprobado.
6. Registra el evento en SQLite.
7. Crea el commit Git correspondiente.

Si posteriormente se modifica el cuerpo, el hash dejará de coincidir y el documento ya no podrá considerarse verificado.

No necesitamos desarrollar un sistema de versionado propio: Git ya cubre esa función.

### Hash de aprobación.

No utilizar exclusivamente el hash del cuerpo para determinar si un documento sigue aprobado.

Imaginemos que alguien cambia el cuerpo, pero también que modifica el resumen, las fuentes, las relaciones o los conceptos. Aunque el cuerpo permanezca intacto, el conocimiento representado en el documento ha cambiado.

Por eso, se propone establecer dos hashes:

- `hash_cuerpo`: contenido Markdown sin Frontmatter.
- `revision.hash_aprobado`: huella del contenido revisable, formada por el cuerpo y los metadatos semánticos relevantes.

Esta segunda huella excluirá campos operativos como `fecha_modificacion`, `fecha_revision` o el propio estado de revisión, para evitar dependencias circulares.

Así, cualquier cambio relevante invalidará la aprobación.

## Argumentario

Al comentar sobre la Escuela de Salamanca he recordado una técnica muy utilizada en la escolástica:

> Analizar argumentos

Dada una premisa, analizar argumentos a favor y en contra. Para un posible chatbot o agente que trabaje con argumentos, ¿crearías algún tipo de fichero con argumentos en la Wiki LLM?

Para que un agente futuro debata o analice, necesita una estructura nativa para ello. Añadir "argumento" al TipoDocumento y ampliar el esquema para que, si `tipo == "argumento"`, exija estos campos en el cuerpo o en metadatos extendidos:

- `premisa_central`: La afirmación a debatir.
- `videtur_quod_non` (Argumentos en contra): Lista de puntos.
- `sed_contra` (Argumentos a favor): Lista de puntos.
- `respondeo` (Conclusión o síntesis): La resolución del conflicto.

Esto convierte una Wiki en una base de conocimiento dialéctica, no solo descriptiva:

### Documentos de tipo argumento

El documento tendrá una sección específica en su frontmatter:

```yaml
argumento:
  premisa_central: "La ley natural constituye un fundamento del derecho."
  marco: "Filosofía del derecho"
```

Y el cuerpo Markdown seguirá una plantilla estructurada:

```yaml
# Premisa central

La ley natural constituye un fundamento del derecho.

## Videtur quod non

### Argumento 1

...

### Argumento 2

...

## Sed contra

### Argumento 1

...

### Argumento 2

...

## Respondeo

...

## Fuentes y referencias

...
```

Esto respeta la estructura escolástica, pero evita almacenar listas extensas de argumentos dentro del YAML.

Más adelante podremos convertir cada argumento en una entidad independiente, con identificador, referencias y relaciones propias. No lo haría todavía.

## Perfil

Tarde o temprano acabaremos necesitando:

```YAML
tipo: perfil
```

para:

- autores
- personas
- organizaciones
- conceptos

Así que el sistema debería poder buscar automáticamente los nombres propios de los autores o personajes que aparecen en los textos, buscar en Wikipedia (al menos) y crear perfiles de esos autores. 

De esta manera, también se puede comprobar qué autores citan o son citados por otros autores, influencias, contextos...

También se pueden extraer desde Wikipedia los libros de un determinado autor. De esta manera, podemos saber cuáles hemos incluido en la base de conocimientos y cuáles no.

### Documentos de tipo perfil

Añadir:

```yaml
perfil:
  tipo_entidad: persona
  nombre_canonico: "Francisco de Vitoria"
  alias:
    - "Francisco de Victoria"
  identificadores_externos: []
```

Tipos de entidad:

- persona
- organizacion
- concepto
- obra
- lugar
- evento

**Precaución**: la herramienta podrá sugerir perfiles a partir de nombres propios y consultar fuentes externas, pero no deberá crear perfiles verificados automáticamente a partir de Wikipedia u otras fuentes. Los datos externos también necesitan procedencia y revisión.

## Ejemplo completo de un documento

Este sería el aspecto de un documento de fuente incorporado a OpenCurator:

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
    autores:
      - "Francisco de Vitoria"
    fecha_publicacion_original: "1539"
    fecha_publicacion_edicion: "2017"
    editorial: "Editorial de ejemplo"
    ciudad: "Madrid"
    edicion: "Segunda edición"
    traductor: null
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

conceptos:
  - derecho-natural
  - escolastica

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

hash_cuerpo: "sha256:..."

---

# La Escuela de Salamanca

Contenido del documento...
```

Este ejemplo ilustra la estructura, no significa que todos los campos sean obligatorios en todos los documentos. Por ejemplo, `generacion` no existirá si el documento se ha creado manualmente; `procesamiento` no tendrá sentido para una síntesis redactada directamente.

Para un documento derivado, `fuentes` podrá incluir referencias bibliográficas directas y `basado_en` los documentos de la Wiki que se han utilizado. Así conservamos ambos niveles de procedencia.

## El contrato Pydantic

La implementación tendrá estos modelos:

| Modelo Pydantic | Responsabilidad |
|---|---|
| `DocumentoMetadata` | Modelo raíz del documento |
| `FuenteMetadata` | Referencia externa bibliográfica o documental |
| `ProcesamientoMetadata` | Conversión y extracción |
| `GeneracionMetadata` | Trazabilidad de LLM |
| `DependenciaDocumento` | Documento interno utilizado como fuente |
| `RelacionMetadata` | Relaciones con otros documentos |
| `RevisionMetadata` | Revisión y aprobación |
| `VigenciaMetadata` | Vigencia temporal |
| `ArgumentoMetadata` | Metadatos específicos de argumentos |
| `PerfilMetadata` | Metadatos específicos de perfiles |

Añadiría además tipos reutilizables para:

- Sha256Hash
- Slug
- FechaBibliografica
- FechaConZonaHoraria

### Reglas de validación

Estas reglas sí deberían ser parte del contrato, no simples recomendaciones:

1. Los campos desconocidos se rechazan (extra="forbid").
2. Los identificadores deben ser slugs válidos.
3. Los identificadores deben ser únicos dentro de la Wiki.
4. Los hashes deben cumplir el formato SHA-256.
5. Los documentos verificados deben tener hash_aprobado y aprobado_por.
6. hash_aprobado debe coincidir con el hash actual del cuerpo.
7. Las fuentes deben cumplir los requisitos de su tipo.
8. Las relaciones deben apuntar a documentos existentes, salvo que estén expresamente marcadas como referencias externas en una futura ampliación.
9. Los tags confirmados deben existir en el vocabulario de la Wiki.
10. Los documentos derivados deben poder identificar sus dependencias.
11. Los estados de revisión y vigencia deben validarse independientemente.
12. Las fechas deben respetar los formatos definidos.

Hay una distinción técnica importante: Pydantic puede validar un documento individual, pero no puede comprobar por sí solo que un identificador de relación exista en otra carpeta o que un tag esté en `taxonomy.yaml`. Eso corresponde a un validador de Wiki, que consultará el conjunto de documentos y el vocabulario.

Tendremos, por tanto, dos niveles:

- `oc validate document`: valida un Markdown individual.
- `oc validate wiki`: valida relaciones, identificadores, taxonomía, dependencias y coherencia global.

## Modelo de datos

El modelo debe cumplir cinco requisitos:

1. Portable: los Markdown deben poder utilizarse sin OpenCurator, con Obsidian o cualquier otro editor.
2. Trazable: cada afirmación derivada debe poder relacionarse con sus fuentes.
3. Auditable: debemos distinguir lo que propone una IA de lo que una persona ha validado.
4. Extensible: debe admitir libros, artículos, PDFs, webs, entrevistas, argumentos y perfiles sin rediseñar todo.
5. Sencillo para el MVP: no vamos a convertir el YAML en una base de datos compleja.

Todos los documentos de OpenCurator deberían compartir una estructura común. Los campos específicos de cada tipo se añadirán cuando sean necesarios.

La estructura lógica podría ser:

```txt
DocumentoWiki
│
├── Identidad
│   ├── id
│   ├── titulo
│   ├── tipo
│   └── version_esquema
│
├── Fechas
│   ├── fecha_creacion
│   └── fecha_modificacion
│
├── Procedencia
│   └── fuentes[]
│
├── Dependencias
│   └── basado_en[]
│
├── Procesamiento
│   └── procesamiento
│
├── Generación
│   └── generacion
│
├── Clasificación
│   ├── tags[]
│   └── conceptos[]
│
├── Relaciones
│   └── relaciones[]
│
├── Gobierno
│   ├── revision
│   └── vigencia
│
└── Integridad
    └── hash_cuerpo
```

#### Identidad y tipos documentales

El identificador será un slug único, estable y permanente. No debe cambiar porque modifiquemos el título.

Tipos documentales:

```txt
| Tipo | Finalidad |
|---|---|
| `fuente` | Documento que representa una fuente incorporada a la Wiki |
| `sintesis` | Elaboración de conocimiento a partir de varias fuentes |
| `glosario` | Definiciones de conceptos |
| `faq` | Preguntas y respuestas |
| `indice` | Organización temática de documentos |
| `procedimiento` | Instrucciones o procesos |
| `argumento` | Análisis estructurado de una tesis y sus argumentos |
| `mapa_conceptual` | Representación de conceptos y relaciones |
| `perfil` | Persona, organización, concepto, obra u otra entidad |
```

Si aparece una necesidad nueva, podremos ampliar el enumerado sin romper el resto del modelo.

### Fechas

Podemos utilizar `datetime` con zona horaria para las fechas operativas:

```py
fecha_creacion: "2026-12-04T10:30:00+01:00"
fecha_modificacion: "2026-12-04T11:15:00+01:00"
```

Para las fechas bibliográficas, podemos utilizar una cadena con precisión variable:

```py
fecha_publicacion_original: "1557"
fecha_publicacion_edicion: "2020-05"
```

¿Por qué no utilizar siempre date?

Porque muchas fuentes sólo indican el año de publicación. Convertir 1557 en 1557-01-01 inventaría una precisión que no tenemos.

Mejor aceptar exclusivamente estos formatos:

- YYYY
- YYYY-MM
- YYYY-MM-DD

El validador comprobará que la fecha es válida.

### Fuentes externas

Una fuente tendrá su propio identificador, que podrá utilizarse desde diferentes documentos de la Wiki.

Modelo:

```yaml
fuentes:
  - id: fuente-vitoria-001
    tipo: libro
    titulo: "Relectio de Indis"
    autor:
      - "Francisco de Vitoria"

    fecha_publicacion_original: "1539"
    fecha_publicacion_edicion: "2017"

    editorial: "Editorial de ejemplo"
    ciudad: "Madrid"
    edicion: "Segunda edición"
    traductor: null
    isbn: "9780000000000"

    paginas_citadas: "45-52"
```

Tipos de fuente iniciales:

- pdf
- url
- libro
- capitulo_libro
- articulo_academico
- transcripcion
- manual
- entrevista
- audio
- video
- documento_manual
- api

Campos comunes:

| Campo | Obligatorio |
|---|---|
| `id` | Sí |
| `tipo` | Sí |
| `titulo` | Recomendado |
| `autor` | No |
| `fecha_publicacion_original` | No |
| `licencia` | No |

Campos específicos:

| Tipo | Campos específicos |
|---|---|
| PDF | `archivo_original`, `hash_original` |
| URL | `url`, `fecha_consulta` |
| Libro | `editorial`, `edicion`, `isbn`, `traductor`, `ciudad` |
| Capítulo | `libro_contenedor`, `paginas` |
| Artículo académico | `revista`, `volumen`, `numero`, `doi` |
| Audio | `archivo_original`, `duracion` |
| Video | `url` o `archivo_original`, `duracion` |

Mejor no hacer obligatorio que todos los campos bibliográficos estén presentes. El sistema debe distinguir entre información desconocida e información que no se aplica.

Para una fuente PDF, por ejemplo, archivo_original sí será obligatorio. Para un libro físico que no hemos digitalizado, no.

Una decisión adicional: no duplicaría el registro completo de un libro en cada documento que lo cita. El identificador de fuente permitirá reutilizarlo. Más adelante podremos tener un catálogo bibliográfico común en `_meta/bibliography/`, pero no necesitamos implementarlo en el MVP.

### Dependencias entre documentos

Un documento derivado debe indicar de qué documentos de la Wiki procede.

```yaml
basado_en:
  - documento_id: escuela-salamanca
    hash_cuerpo: "sha256:..."

  - documento_id: derecho-natural
    hash_cuerpo: "sha256:..."
```

El hash representa la versión exacta del contenido que se utilizó.

Esto permite detectar que una síntesis se ha construido a partir de una versión anterior de una fuente.

Mejor no incluir `cobertura_fuentes: 87%` en la versión inicial. Ese porcentaje puede dar una falsa impresión de precisión si no tenemos una definición rigurosa de cómo se calcula.

Más adelante podremos incorporar indicadores de cobertura con una metodología explícita.

### Procesamiento y generación

Separar el procesamiento técnico de la generación mediante modelos.

```yaml
procesamiento:
  herramienta: marker
  version_herramienta: "1.2.0"
  fecha_conversion: "2026-12-04T10:30:00+01:00"
```

Y: 

```yaml
generacion:
  proveedor: ollama
  modelo: qwen3
  fecha: "2026-12-04T11:00:00+01:00"
  prompt_id: metadata-extractor
  prompt_version: "2.0"
  parametros:
    temperature: 0.2
  tokens_entrada: 4500
  tokens_salida: 320
```

Los campos de tokens y costes serán opcionales.

No guardar claves API, credenciales ni información sensible en los documentos Markdown.

También mantendría en SQLite el historial completo de ejecuciones. El YAML reflejará la generación que produjo la versión actual del documento; SQLite y Git permitirán reconstruir el historial.

### Clasificación y vocabulario

Utilizar dos campos:

```yaml
tags:
  - historia
  - filosofia-politica

conceptos:
  - derecho-natural
  - escolastica
``` 

La diferencia:

- `tags`: categorías de clasificación.
- `conceptos`: entidades o ideas mencionadas en el documento.

Los tags deberán pertenecer al vocabulario controlado de la Wiki, salvo que estén expresamente marcados como propuestas pendientes.

No permitiría que un LLM añada etiquetas nuevas directamente al vocabulario oficial.

El proceso será:

1. El LLM propone etiquetas.
2. RapidFuzz compara las propuestas con el vocabulario.
3. Si hay una coincidencia clara, se sugiere la etiqueta existente.
4. Si no hay coincidencia, se registra una nueva propuesta.
5. Una persona o una política explícita de la Wiki decide si se incorpora.

No utilizar un umbral del 85 % como regla universal. La similitud textual depende de la longitud y naturaleza de los términos. Para el MVP, la coincidencia automática sólo debería aplicarse a casos muy claros; los casos dudosos se mostrarán para revisión.

### Relaciones

Modelo propuesto:

```yaml
relaciones:
  - destino: escuela-de-salamanca
    tipo: relacionado_con
    estado: confirmada
    justificacion: "Comparte contexto histórico y doctrinal."
    origen: humano

  - destino: segunda-escolastica
    tipo: relacionado_con
    estado: sugerida
    justificacion: "El modelo detecta una posible relación conceptual."
    origen: ia
```

Estados:

- sugerida
- confirmada
- rechazada

Tipos iniciales:

- relacionado_con
- parte_de
- deriva_de
- contradice
- apoya
- amplia
- cita
- influye_en
- escrito_por
- trata_sobre

No necesitamos implementar todos los tipos en el MVP, pero sí dejar definido el modelo extensible.

`origen` podrá ser `humano`, `ia` o `sistema`.

La relación confirmada será la única que se considere conocimiento validado para los usos que exijan relaciones fiables.

### Modelo completo

```yaml
version_esquema: "1.0"

id: identificador-unico
titulo: "Título del documento"
tipo: fuente

fecha_creacion: "2026-12-04T10:30:00+01:00"
fecha_modificacion: "2026-12-04T10:30:00+01:00"

fuentes: []
basado_en: []

procesamiento: null
generacion: null

tags: []
conceptos: []
relaciones: []

argumento: null
perfil: null

revision:
  estado: borrador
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

hash_cuerpo: null
```

Los bloques `argumento` y `perfil` sólo se utilizarán cuando corresponda. Los demás campos tendrán sus validaciones y valores predeterminados adecuados.

No hagamos un esquema excesivamente rígido.

Pydantic debe ser estricto con la estructura, los tipos y los campos desconocidos. Pero no debemos exigir que todos los documentos contengan todos los datos.

Una fecha bibliográfica desconocida no debe impedir incorporar un libro. Un documento manual no necesita proveedor LLM. Una síntesis puede tener varias fuentes y un procedimiento puede necesitar una fecha de revisión recomendada.

La fiabilidad no consiste en rellenar todos los campos: consiste en no confundir los datos conocidos, los desconocidos y los inferidos.

## Gobierno: revisión y vigencia

Aquí hay ser especialmente estrictos.

### Estado de revisión

```yaml
revision:
  estado: pendiente_revision
  revisado_por: null
  fecha_revision: null
  aprobado_por: null
  fecha_aprobacion: null
  hash_aprobado: null
  notas: null
```

Estados permitidos:

- borrador
- pendiente_revision
- verificado
- rechazado

La diferencia entre revisión y aprobación es importante:

- revisado_por: quién examinó el documento.
- aprobado_por: quién autorizó su incorporación como conocimiento verificado.

Para el MVP, una misma persona podrá revisar y aprobar. Pero el modelo no debe obligarnos a que siempre sea la misma.

El sistema calculará el hash del cuerpo y lo comparará con `hash_aprobado`.

Si el contenido cambia después de la aprobación, el documento dejará de considerarse verificado hasta que se revise de nuevo.

### Vigencia

```yaml
vigencia:
  estado: vigente
  fecha_revision_recomendada: null
  motivo: null
``` 

Estados:

- vigente
- requiere_revision
- obsoleto

Esto permite que un documento siga siendo históricamente válido, pero que ya no sea adecuado para responder preguntas sobre la situación actual.

Por ejemplo, un procedimiento técnico puede haber sido aprobado correctamente en 2024 y quedar obsoleto tras un cambio normativo en 2026.

**Importante**: ni la generación ni la conversión podrán aprobar un documento. La transición a verificado deberá realizarse mediante una operación de OpenCurator que registre la identidad del aprobador y la versión exacta aprobada.

## Siguientes pasos

1. Implementar el modelo:

```txt
1. schemas/enums.py
2. schemas/fuente.py
3. schemas/relacion.py
4. schemas/revision.py
5. schemas/documento.py
6. schemas/validators.py
7. Una carpeta tests/schemas/ con ejemplos válidos e inválidos.
```

Y preparar tres documentos de prueba:

- Una fuente bibliográfica basada en un libro.
- Una síntesis que utilice varias fuentes.
- Un documento de tipo argumento con estructura escolástica.

Los tres deberán poder convertirse a Markdown, cargarse de nuevo desde su YAML y validarse sin pérdida de información.


2. Definir una serie de documentos:

| Documento | Contenido |
|---|---|
| `PRD.md` | Qué problema resuelve WikiForge y qué incluye el MVP |
| `ARCHITECTURE.md` | Arquitectura y módulos |
| `DATA_MODEL.md` | Esquema YAML y modelos Pydantic |
| `PIPELINE.md` | Flujo de ingesta y procesamiento |
| `CLI_SPEC.md` | Comandos y parámetros |
| `LLM_PROVIDERS.md` | Integración con Ollama y OpenRouter |
| `JOBS.md` | Scheduler, dependencias e idempotencia |
| `ROADMAP.md` | Fases de desarrollo |
| `TESTING.md` | Pruebas y criterios de aceptación |
| `AGENTS.md` | Instrucciones de trabajo para OpenCode |
| `README.md` | Documentación para GitHub |

No pasemos todavía a FastAPI, Lovable ni OpenCode para desarrollar funcionalidades. Primero implementemos y probemos este contrato de datos. 

Cuando los tres documentos de prueba funcionen correctamente, tendremos una base firme para preparar DATA_MODEL.md y el resto de la documentación técnica.

Así evitaremos tener que interpretar decisiones que todavía no hemos cerrado. 


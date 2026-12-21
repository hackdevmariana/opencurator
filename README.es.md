# OpenCurator (`oc`)

🌐 [English](README.md) | [Español](README.es.md)

> Transforma documentos brutos en conocimiento estructurado, verificable y soberano.

OpenCurator es un conjunto de herramientas CLI diseñado para ingerir, enriquecer y validar documentos con el fin de construir bases de conocimiento auditables e impulsadas por LLM (LLM Wikis). Hace cumplir una trazabilidad estricta y separa la generación de IA de la curación humana, asegurando que mantengas el control absoluto de tu infraestructura intelectual.

## Filosofía Central

1. **Markdown es la Verdad Documental**: El conocimiento vive en archivos Markdown portables y legibles por humanos, con un frontmatter YAML estricto. Sin bases de datos propietarias secuestrando tu contenido.
2. **Git es la Verdad Histórica**: El control de versiones rastrea cada cambio, garantizando una auditoría total y la reversibilidad de las decisiones.
3. **SQLite es el Estado Operativo**: Una base de datos local ligera rastrea trabajos, registros de ejecución, dependencias y caché — *nunca* el contenido del documento en sí.
4. **El LLM Propone, el Código Valida**: Los modelos de IA sugieren metadatos, etiquetas y relaciones, pero el código determinista (Pydantic) hace cumplir el esquema. No se permiten alucinaciones estructurales en el estado curado.
5. **Soberanía por Diseño**: Los modelos son componentes intercambiables (Ollama local o APIs remotas), no los dueños de tu conocimiento.

## Características Principales

- **Triaje Epistemológico (`oc triage`)**: Un portero que clasifica y filtra los documentos entrantes *antes* de que entren en tu base de conocimiento, evitando que el ruido contamine tu corpus.
- **Descubrimiento Proactivo (`oc discover`)**: Va más allá de la búsqueda pasiva. Analiza tu corpus existente para identificar autores faltantes, conceptos no vinculados y relaciones potenciales que no sabías que estabas buscando.
- **Validación Estricta**: Validación de esquemas con Pydantic v2 para todo el frontmatter YAML. Si no coincide con el contrato, no se cura.
- **Trazabilidad**: Hashing SHA-256 de los cuerpos de los documentos y preservación del texto sin procesar para detectar cambios no autorizados y mantener la procedencia.
- **Listo para Agentes (`opencurator-mcp`)**: Expone tu conocimiento curado a los agentes de IA a través del Model Context Protocol (MCP), permitiéndoles consultar tu biblioteca sin poseerla ni alterarla.
- **CLI-First y Modular**: Diseñado para automatización, scripting y procesamiento por lotes. El ecosistema está intencionadamente dividido para evitar la hinchazón monolítica (Core, Utils, MCP).

## Stack Tecnológico

- **Lenguaje**: Python 3.10+
- **CLI**: Typer + Rich
- **Validación**: Pydantic v2
- **Datos**: SQLite (estado operativo), YAML (metadatos), Markdown (contenido)
- **IA**: Ollama (local), OpenRouter / OpenAI (remoto)
- **Ingesta**: `markitdown` (PDFs), `trafilatura` (URLs)

## Primeros Pasos

### 1. Instalación

Clona el repositorio e instala las dependencias en un entorno virtual:

```bash
git clone https://github.com/opencurator/opencurator.git
cd opencurator
python3 -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -e .
```

### 2. Configuración del Entorno

OpenCurator puede detectar automáticamente tu entorno LLM local (ej. Ollama) y generar un archivo de configuración válido:

```bash
oc setup
```

### 3. Inicializar un Proyecto

Crea un nuevo directorio de base de conocimiento con la estructura requerida:

```bash
mkdir my-wiki && cd my-wiki
oc init
```

### 4. Ingerir y Triar Conocimiento

Ingiera un solo PDF, una URL o un directorio entero. El sistema los colocará en un área de preparación para su revisión:

```bash
oc triage pdf path/to/document.pdf
# o triar un directorio completo
oc triage dir path/to/documents/
```

### 5. Descubrir y Enriquecer

Una vez que los documentos están en tu biblioteca, deja que el sistema encuentre proactivamente lagunas y relaciones:

```bash
oc discover
oc enrich-profiles
```

### 6. Validar la Integridad

Audita todos los archivos Markdown para asegurar que cumplen estrictamente con el esquema Pydantic antes de la curación final:

```bash
oc validate
```

## Estructura del Proyecto

```text
opencurator/
├── core/           # Lógica de negocio (ingesta, validación, proveedores LLM)
├── cli/            # Comandos CLI de Typer y análisis de configuración
├── schemas/        # Modelos Pydantic v2 que definen el contrato de datos
├── tests/          # Pruebas unitarias y de integración
├── docs/           # Arquitectura, PRD y especificaciones del modelo de datos
├── openspec/       # Registros de desarrollo guiado por especificaciones
├── pyproject.toml  # Metadatos del proyecto y puntos de entrada CLI
└── README.md       # Este archivo
```

*(Nota: El ecosistema está diseñado para ser modular. `opencurator-utils` maneja operaciones genéricas de archivos, y `opencurator-mcp` maneja la comunicación con agentes, manteniendo el núcleo ligero y enfocado).*

## Licencia

MIT

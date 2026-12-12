# Design: add-rename-pdfs

## Context
El repo ya tiene los bloques necesarios: el protocolo `LLMProvider`
(`core/ingestion/llm_provider.py`, método `generar(prompt) -> str`),
`OllamaProvider` (envía `format: json`, reintentos, errores como
`ValueError`), el patrón de limpieza de respuestas JSON
(`_limpiar_respuesta` en `core/ingestion/metadata.py`), la fábrica
`crear_llm(config)` y las clases de prueba `FakeLLM` en `tests/cli/`.
`oc rename` (requisito base) ya normaliza nombres de archivo sin LLM; este
change añade el comando semántico aparte.

## Goals / Non-Goals

**Goals:**
- Renombrar masivamente PDFs a `Autor__Titulo.pdf` de forma segura
  (dry-run por defecto, cero sobrescrituras, determinista).
- Lógica de extracción y de nombre en core puro, testeable sin Ollama.

**Non-Goals:**
- Recursividad, OCR de PDFs escaneados, renombrar dentro de zip, editar el
  PDF (metadatos internos), integración con `oc ingest`/proyecto.

## Decisions

1. **Capability nueva `core-extraction`** (mandato): separa la extracción
   para renombrado de `core-ingestion` (que arma documentos completos con
   título/tags/resumen/conceptos). Reutiliza solo el protocolo `LLMProvider`.
2. **`pypdf` como dependencia nueva** (justificación): lectura de texto por
   página de las primeras 3 páginas sin convertir el documento entero; puro
   Python, sin dependencias de sistema. Alternativa descartada: reutilizar
   `convertir_pdf` (MarkItDown) que convierte el documento completo, es más
   pesado y no da control por página.
3. **Contrato de `extraer_metadatos_pdf(ruta, llm)`** — función sin efectos
   secundarios (nunca renombra ni escribe):
   - Lee el texto de las primeras 3 páginas (ventana de ~6000 chars).
   - Prompt en español pidiendo JSON estricto `{"autor": "...", "titulo": "..."}`.
   - Ambos campos no vacíos → devuelve `ExtraccionPdf` (dataclass
     congelada: `autor`, `titulo`). Claves extra ignoradas.
   - Problemas recuperables por archivo → lanza `ErrorExtraccion`, **subclase
     de `ValueError`** con `motivo` ∈ `sin_texto` | `json_invalido` |
     `campos_vacios`. Cumple el mandato AGENTS "JSON de LLM irrecuperable =
     ValueError, nunca resultado vacío silencioso".
   - Fallos de transporte del LLM (el `ValueError` de `OllamaProvider`) y
     `OSError` **propagan sin envolver**, para que el CLI distinga
     "archivo malo" (continúa) de "LLM caído" (exit 2).
4. **`construir_nombre_pdf(autor, titulo)`** (puro, mismo módulo):
   - Acentos → ASCII con NFKD **sin bajar mayúsculas** (patrón de
     `core/names.py` pero conservando el caso original).
   - Elimina caracteres peligrosos (`<>:"/\|?*` y de control) — regex
     propia del módulo (core no puede importar de `cli.rename`).
   - Ejecuciones de espacios → `_`; recorta `_` de los extremos de cada
     parte; une con `__`; extensión `.pdf` normalizada en minúsculas.
   - Ejemplo: `Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf`.
5. **`config.yaml` es obligatoria** (decisión aprobada: opción A): sin
   config → rojo sugiriendo `oc init`/`oc setup` y exit 2, igual que el
   resto de comandos con LLM y según el requisito base de `cli-layer`.
   Precedencia del modelo: `--model` > modelo de `config.yaml`; `base_url`
   siempre de `config.yaml`. Sin fallback a `qwen2.5:7b` (ese es el default
   que `oc init` escribe en la config).
6. **Dry-run también usa el LLM**: las propuestas necesitan extracción; el
   flag `--apply` gatea únicamente el renombrado (no la lectura).
7. **Aislamiento por archivo**: un PDF con problema nunca aborta el lote;
   fila en la tabla y sigue. Solo directorio inexistente, config ausente o
   LLM caído → exit 2.
8. **Colisión de destino**: no se sobrescribe jamás; ese fichero queda sin
   tocar con estado `⚠️ Destino existe` (celda roja) y el resto continúa;
   exit 0 — vetoable (alternativa: exit 2).
9. **Estados de la columna `Estado`**: `⏳ Pendiente` (dry-run válido),
   `✓ Renombrado`, `✓ Sin cambios` (propuesto == actual),
   `⚠️ Revisar manualmente` (JSON inválido o campos vacíos),
   `⚠️ Sin texto` (escaneado), `⚠️ Destino existe` — vetoable el texto
   exacto salvo `⚠️ Revisar manualmente`, que es mandato.
10. **Sin PDFs**: amarillo `No se encontraron archivos PDF` + exit 0
    (consistencia con `oc unpack`).
11. **Determinismo**: archivos ordenados por nombre; la tabla respeta ese
    orden; sin dependencia de orden de dict/set.
12. **Tests**: `FakeLLM` con respuestas enlatadas (patrón de `tests/cli/`)
    para JSON bueno/malo/vacío; tests de core monkeypatchan la lectura de
    páginas `_texto_paginas` (sin PDFs reales) + un PDF mínimo creado a mano
    para la ruta real de pypdf; CLI parchea `crear_llm` para inyectar el
    FakeLLM.

## Risks / Trade-offs

- **El LLM alucina autor/título** → dry-run por defecto es la red de
  seguridad; nada se renombra sin `--apply`.
- **Dependencia nueva (`pypdf`)** → justificada arriba; si se prefiere
  cero dependencias, alternativa MarkItDown completa (más lenta).
- **Nombres muy largos** (>255 bytes del filesystem) → fuera de alcance;
  no se trunca (riesgo asumido para la hackathón).
- **Colisión sale en exit 0** → scripts no lo detectan por código; vetoable.
- **Confusión con `oc rename`** → docstrings y ayuda distinguen ambos
  comandos explícitamente.

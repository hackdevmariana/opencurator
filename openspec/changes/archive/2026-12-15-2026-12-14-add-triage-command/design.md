# Design: add-triage-command

## Context
`convertir_pdf` (intocable) convierte el PDF completo; `pypdf>=4` ya está en
`pyproject.toml` y permite leer solo las primeras páginas. Existen patrones
reutilizables: tabla Rich (rename-pdfs), progreso (glossary), JSON estricto con
`ValueError` (split), `load_config`/`crear_llm` con `crear_llm` monkeypacheable
en tests.

## Decisions

1. **Categorías**: `CATEGORIAS = ("Libro", "Articulo", "Ensayo", "Capitulo",
   "Resumen", "Resena", "Anuncio", "Legislacion", "Otro")` en core (fuente única, sin
   tildes/ñ porque son nombres de carpeta); `CATEGORIA_ERROR = "Desconocido"`
   y carpeta `errores/` son especiales, fuera del tuple. Cada categoría tiene
   su subcarpeta `triage/<categoria>/`, incluidas `Resumen/`, `Resena/` y
   `Anuncio/` y `Legislacion/` para que el curador decida si ingerirlas.
2. **Extracción** (`extraer_texto(ruta)`): PDF con `pypdf.PdfReader` sobre las
   primeras `PAGINAS_TRIAGE = 5` páginas (sin tocar converters.py); `.md`/`.txt`
   lectura directa; todo truncado a `MAX_CHARS = 6000`. PDF ilegible/vacío o
   permiso denegado → `ValueError`. Otras extensiones se ignoran (aviso
   amarillo al final, no se mueven). Escaneo no recursivo del directorio.
3. **Prompt estricto con definiciones** (`prompt_clasificacion(texto)`): para
   cada categoría, definición breve + ejemplo, con énfasis en distinguir
   Libro vs Resumen vs Resena vs Anuncio vs Legislacion (p. ej. "Un PDF de 3 páginas con
   ISBN, precio, QR de compra y sin contenido argumentativo es un Anuncio, no
   un Libro. Un PDF que resume los puntos clave de una obra mayor es un
   Resumen, no un Libro. Un PDF que critica o analiza una obra existente es
   una Reseña, no un Libro. Un Real Decreto o norma con número de BOE es Legislacion, no un Articulo."). Exige SOLO
   `{"categoria": "<una de CATEGORIAS>", "confianza": "alta|media|baja"}`.
   `clasificar_archivo(texto, llm)` limpia fences, `json.loads` y devuelve un
   dataclass congelado `Clasificacion(categoria, confianza)`; exige `categoria`
   ∈ CATEGORIAS y `confianza` ∈ {alta, media, baja}; cualquier fallo →
   `ValueError` (nunca fallback silencioso).
4. **`confianza: baja` marca la fila**: en la tabla, la celda
   `Categoría propuesta` muestra `Libro ⚠️ baja` (amarillo) cuando la
   confianza es `baja`; `alta` y `media` no marcan. La confianza NO enruta
   (solo `categoria` decide el destino).
5. **Sin init, con config**: el comando opera sobre un directorio externo; solo
   exige `config.yaml` en el cwd → `load_config()` → rojo exit 2 si falta.
   Orden: validar directorio (existe y es dir, exit 2) → config/LLM (exit 2) →
   escanear → clasificar → tabla → mover si `--apply`.
6. **Dry-run por defecto**: tabla `Archivo | Categoría propuesta | Destino`
   (Destino = `triage/<categoria>/`), hint
   `Para aplicar: oc triage <directorio> --apply`, exit 1 con pendientes;
   vacío → amarillo `No hay archivos para clasificar` + exit 0.
7. **`--apply`**: `Path.rename` a `<directorio>/triage/<categoria>/` (crea
   padres); destino existente → fila amarilla `⚠️ Destino existe`, no se
   sobrescribe; error por archivo (lectura/LLM/JSON/categoría desconocida) →
   `Desconocido` a `triage/errores/` con aviso amarillo, el lote continúa.
   Resumen verde `✓ N archivos clasificados`; si hubo errores también amarillo
   `Aviso: M archivos con errores en triage/errores/` y exit 1; limpio → exit 0.
8. **Progreso**: barra Rich con Spinner + MofN durante la clasificación
   (mismo patrón que `generate glossary`).
9. **Core puro con I/O designada**: `clasificar_archivo(texto, llm)` es pura
   (el texto llega de fuera); `extraer_texto` es la función de lectura
   designada. El prompt y el parseo viven en core; el CLI solo escanea, mueve
   y renderiza.
10. **Spec**: 1 ADDED en `cli-layer` + 1 ADDED en `core-classification`
    (capability nuevo que se materializará en `openspec/specs/core-classification/`
    al archivar). Sin conflictos con changes abiertos.

## Risks / Trade-offs
- PDFs escaneados (sin texto) → error por archivo → `triage/errores/`
  (comportamiento deseado, no aborta).
- `pypdf` puede fallar en PDFs corruptos → mismo manejo (ValueError por
  archivo).
- Dry-run exit 1 se alinea con merge/enrich (apply-style con pendientes).
- Truncado a 6000 chars / 5 páginas puede perder pistas en libros con portada
  larga: aceptable para clasificación.

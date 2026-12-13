# add-dedup-command

## Why
Los directorios de PDFs acumulan duplicados que `oc deduplicate` no detecta:
ese comando compara `hash_cuerpo` de los `.md` del proyecto (duplicados
exactos), no similitud difusa de PDFs en un directorio arbitrario. Un mismo
libro descargado dos veces con nombres distintos (`PracticalAnarchy.pdf` vs
`Anarquia_Cotidiana.pdf`) pasa desapercibido.

## What Changes
- cli-layer (ADDED): `oc dedup <directorio> [--threshold <porcentaje>] [--delete]`
  — detecta PDFs duplicados por similitud de contenido
  (`difflib.SequenceMatcher`, umbral por defecto 85%), muestra una tabla Rich
  en modo dry-run (el de por defecto), y con `--delete` borra los duplicados
  conservando el nombre más limpio. Exit 1 si hay duplicados sin borrar, 0 si
  no hay o se borraron, 2 en errores de ejecución. No requiere proyecto
  inicializado ni `config.yaml`.
- core-ingestion (ADDED): `detectar_duplicados(directorio, umbral)` — lógica
  pura de detección (hash SHA-256 primero, extracción con `convertir_pdf` solo
  para hashes distintos, `SequenceMatcher(autojunk=False)`) y
  `elegir_conservado(grupo)` para la regla de conservación.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-layer`: nuevo requisito "the CLI MUST expose a dedup command".
- `core-ingestion`: nuevo requisito "detectar_duplicados MUST group PDFs by
  content similarity".

## Impact
- `cli/main.py`: comando `dedup` (tabla, exit codes, `--delete`)
- `core/ingestion/dedup.py`: módulo nuevo (no se toca `converters.py`)
- `tests/core/ingestion/test_dedup.py` y `tests/cli/test_dedup.py`: nuevos
- `docs/commands.md`: regenerar (nuevo comando de primer nivel)
- Coexistencia: `oc deduplicate` (hash exacto de `.md` del proyecto) queda
  intacto; `oc dedup` es complementario (similitud difusa de PDFs).

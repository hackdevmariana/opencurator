# Tasks: add-triage-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas ADDED de
      cli-layer y core-classification
- [x] 1.2 Validar con `openspec validate 2026-12-14-add-triage-command --strict`
      y esperar la aprobación del usuario para la FASE 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `core/classification/triage.py`: `CATEGORIAS`, `CATEGORIA_ERROR`,
      `MAX_CHARS`, `PAGINAS_TRIAGE`, `Clasificacion` (dataclass congelada),
      `extraer_texto` (pypdf 5 páginas / md / txt, truncado 6000),
      `prompt_clasificacion` (definiciones+ejemplos por categoría),
      `clasificar_archivo(texto, llm) -> Clasificacion` (JSON estricto,
      ValueError ante fallos)
- [x] 2.2 `cli/main.py`: comando `triage <directorio> [--apply]` (valida
      directorio → config → escanea → clasifica con progreso Spinner+MofN →
      tabla Rich; dry-run hint exit 1; --apply mueve con `errores/` y resumen;
      confianza baja marca la fila)
- [x] 2.3 Tests core (`tests/core/classification/test_triage.py`): prompt pide
      JSON con las 9 categorías y definiciones/ejemplos (Libro≠Resumen≠Resena≠Legislacion
      ≠Anuncio); JSON válido → `Clasificacion(categoria, confianza)`; JSON
      inválido/categoría fuera/confianza inválida → ValueError; extracción
      md/txt truncada a MAX_CHARS; extracción PDF con
      `tests/fixtures/minimal.pdf`; archivo ilegible/vacío → ValueError
- [x] 2.4 Tests CLI (`tests/cli/test_triage_command.py`): dry-run no mueve y sale con 1
      + tabla+hint; `--apply` mueve a `triage/<categoria>/`; confianza baja →
      celda con `⚠️ baja` y destino igual; directorio inexistente → exit 2; sin
      config.yaml → exit 2; directorio vacío → amarillo exit 0; error
      LLM/lectura → `triage/errores/` + aviso + exit 1 sin abortar; destino
      existente no se sobrescribe; otras extensiones ignoradas con aviso
      amarillo

## 3. Verificación
- [x] 3.1 `pytest tests/core/classification/test_triage.py tests/cli/test_triage_command.py -v` en verde
- [x] 3.2 `pytest tests/ -q` en verde
- [x] 3.3 `openspec validate 2026-12-14-add-triage-command --strict` en verde
- [x] 3.4 Regenerar `docs/commands.md` (comando nuevo)

## 4. Enmienda: categoría Legislacion (9 categorías)
- [x] 4.1 `CATEGORIAS` + prompt (definición/ejemplos Real Decreto, Ley Orgánica, BOE) + JSON inline en `core/classification/triage.py`; deltas core-classification y cli-layer actualizados a 9 categorías; tests core+CLI actualizados + regresión Real Decreto/BOE → Legislacion
- [x] 4.2 Verificación: pytest dirigido, pytest completo, openspec validate --strict y re-archivo con specs base sincronizados

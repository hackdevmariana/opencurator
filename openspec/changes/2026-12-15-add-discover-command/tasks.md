# Tasks: add-discover-command

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y los deltas ADDED de
      cli-layer, core-discovery y documento-schema
- [x] 1.2 Validar con `openspec validate 2026-12-15-add-discover-command --strict`
      y esperar la aprobación del usuario para la FASE 2

## 2. Fase 2 — implementación (tras aprobación)
- [x] 2.1 `schemas/documento.py`: campo `entidades: List[str] = Field(default_factory=list)`
      en la sección Classification (sin tocar otros módulos de schema)
- [x] 2.2 `core/discovery.py`: `MAX_CHARS_DESCUBRIMIENTO`,
      `EntidadesDescubiertas` (dataclass congelada),
      `prompt_descubrimiento` (filtro de ruido + JSON estricto de 3 listas),
      `descubrir_entidades(texto, llm)` (ValueError ante fallos),
      `fusionar_entidades` (unión, dedup casefold, orden alfabético),
      `inyectar_entidades(ruta, detectadas) -> bool` (cuerpo byte a byte,
      sin cambios → False)
- [x] 2.3 `cli/main.py`: comando `discover <directorio> [--apply]`
      (valida directorio → config → escanea .md no recursivo → omite sin
      frontmatter con aviso → clasifica con progreso → tabla Rich → script
      con un `oc generate profile --skip-existing` por autor → dry-run hint
      exit 1 / --apply inyecta con resumen y errores → exit 1)
- [x] 2.4 Tests core (`tests/core/test_discovery.py`): prompt con filtro de
      ruido (ignorar "Juan comentó…") y JSON estricto; JSON válido →
      EntidadesDescubiertas; JSON inválido/claves ausentes/no-listas →
      ValueError; fusión idempotente y ordenada; inyección preserva el
      cuerpo byte a byte y devuelve False sin cambios; truncado a MAX_CHARS
- [x] 2.5 Tests CLI (`tests/cli/test_discover_command.py`): dry-run no
      escribe y sale con 1 + tabla + script + hint; --apply inyecta
      `entidades:` y preserva cuerpo; re-ejecución --apply → sin cambios
      exit 0; directorio inexistente → exit 2; sin config.yaml → exit 2;
      sin .md → amarillo exit 0; sin entidades → amarillo exit 0; error
      LLM por archivo → aviso, archivo intacto, lote continúa, exit 1;
      archivo sin frontmatter → omisión amarilla; otras extensiones →
      recuento amarillo; script con un comando por autor

## 3. Verificación
- [x] 3.1 `pytest tests/core/test_discovery.py tests/cli/test_discover_command.py -v` en verde
- [x] 3.2 `pytest tests/ -q` en verde
- [x] 3.3 `openspec validate 2026-12-15-add-discover-command --strict` en verde
- [x] 3.4 Regenerar `docs/commands.md` (comando nuevo)

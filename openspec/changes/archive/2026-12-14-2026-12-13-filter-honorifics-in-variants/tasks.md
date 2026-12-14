# Tasks: filter-honorifics-in-variants

## 1. Artefactos (FASE 1)
- [x] 1.1 Crear proposal.md, design.md, tasks.md y el delta core-generation
      (MODIFIED "the profile variantes helpers MUST be pure functions" +
      blocklist, filtrado de apellido, apellido compuesto y filtro final)
- [x] 1.2 Validar con `openspec validate 2026-12-13-filter-honorifics-in-variants --strict`
      y esperar la aprobación del usuario para la Fase 2


## 2. Fase 2 — generación de variantes
- [x] 2.1 En `core/generation/profile.py` definir la blocklist de honoríficos y
      el matcher tolerante a punto (`casefold + rstrip('.')`)
- [x] 2.2 Ajustar `generar_variantes_automaticas`: ignorar apellido suelto
      honorífico, generar apellido compuesto (dos últimos tokens) cuando el
      sufijo esté presente, derivar inicial/sin-segundo/sin-partículas sin el
      sufijo (limpiando coma final) y aplicar el filtro final de honoríficos
- [x] 2.3 Tests en `tests/core/generation/test_profile.py`: "Roy A. Childs, Jr."
      no genera "Jr." pero sí "Childs, Jr." y "Roy Childs"; comparación
      tolerante a punto ("Roy A. Childs Jr" sin "Jr" suelto); "David S. D'Amato"
      sigue generando "D'Amato"; los 4 tests existentes de variantes en verde


## 3. Verificación
- [x] 3.1 `pytest tests/ -q` en verde
- [x] 3.2 `openspec validate 2026-12-13-filter-honorifics-in-variants --strict` en verde


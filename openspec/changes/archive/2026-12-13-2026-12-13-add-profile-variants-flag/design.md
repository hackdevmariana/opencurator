# Design: add-profile-variants-flag

## Context
`variantes` ya es un campo opcional válido del frontmatter (change
`add-author-normalization-rename-pdfs`, archivado) y `renderizar_markdown`
ya preserva la lista existente al regenerar. `core/names.py` expone
`PARTICULAS = {von, de, del, la, el, y, van, der, los, las}`. Los tests de
CLI de perfil viven en `tests/cli/test_generate_profile.py` (fixtures
`proyecto`, `_init`, `_parchear_llm` y `FakeLLM` con contador de llamadas).

## Goals / Non-Goals

**Goals:**
- Declarar variantes al generar, con forma manual y forma automática.
- Lógica de generación/fusión en `core/` (mandato ya existente: "Generation
  logic MUST live in `core/`").
- Sin flags → comportamiento actual intacto.

**Non-Goals:**
- Que el LLM proponga variantes.
- Cambiar `normalizar_autor_desde_perfiles` o `rename-pdfs`.
- Variantes con comas dentro del valor (se parte por `,`, límite aceptado).

## Decisions

1. **Dedup resuelto (aprobado)**: en `generar_variantes_automaticas` el
   dedup es **exacto (case-sensitive)**, primera ocurrencia gana, para que
   sobrevivan las formas en minúsculas/mayúsculas listadas; en
   `mergear_variantes` el dedup es **case-insensitive**, primera ocurrencia
   gana (las existentes ganan sobre las nuevas).
2. **Reglas de `generar_variantes_automaticas(nombre)`** con
   `tokens = nombre.split()`:
   1. nombre completo canónico;
   2. inicial del segundo nombre → `tokens[0] + " " + tokens[1][0] + "." +
      resto` (requiere ≥2 tokens; "Joseph Alois Schumpeter" → "Joseph A.
      Schumpeter");
   3. sin segundo nombre → `tokens[0] + tokens[2:]` (solo con ≥3 tokens; si
      no, produciría un token suelto);
   4. solo apellido → último token;
   5. canónico en minúsculas; 6. canónico en mayúsculas;
   7. minúsculas de la variante 2 ("joseph a. schumpeter"; solo si existe
      la regla 2);
   8. sin partículas → tokens cuya minúscula esté en `PARTICULAS`
      eliminados ("Ludwig von Mises" → "Ludwig Mises"; se omite si el
      resultado queda vacío o idéntico).
   Luego: `strip` + descarte de vacíos → dedup exacto (primera gana) → orden
   alfabético con clave `str.casefold` (sort estable → determinista).
3. **`mergear_variantes(existentes, nuevas)`**: `strip`, descarta vacíos;
   dedup case-insensitive **entre existentes** (primera gana); una entrada
   de `nuevas` se descarta si su forma case-insensitive ya está en el
   resultado (ganan las existentes), pero las formas de case distintas
   **dentro de nuevas** se conservan (solo se quitan duplicados exactos);
   orden: existentes primero, luego nuevas. Motivo: el escenario aprobado de
   `--auto-variantes` exige que las formas minúsculas/mayúsculas lleguen al
   frontmatter incluso al fusionarse con una lista previa vacía, cosa que un
   merge case-insensitive total impediría.
4. **`renderizar_markdown(..., variantes_nuevas: Optional[List[str]] =
   None)`**: `None` → solo preservar las existentes (comportamiento actual);
   con valor → `finales = mergear_variantes(previas, variantes_nuevas)`.
5. **CLI**: `--variantes` se parte por `,` con `strip` y vacíos fuera;
   `nuevas = mergear_variantes(auto, manuales)` cuando hay ambos flags;
   parseo vacío → `None` (no toca el frontmatter). Los flags no cambian
   exit codes ni la validación de slug/menciones existente.
6. **Orden de fusión al regenerar**: existentes primero; con
   `--auto-variantes` repetido el resultado es estable (la lista previa ya
   estaba ordenada).

## Risks / Trade-offs
- El frontmatter puede crecer con formas de case redundantes para el
  matcher (su clave ya es case-insensitive) — aceptado: son para display y
  para formas vistas en la wild.
- Un `--variantes` manual no sobreescribe la case de una existente (gana la
  existente) — documentado en el escenario de merge.
- La regla 3 no aplica con nombres de 2 tokens (no se genera un token
  suelto) — cubierta por test de borde.

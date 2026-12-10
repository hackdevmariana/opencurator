# Tests humanos de OpenCurator

Ejecutar en orden. Anotar fricciones en `TODO-UX.md`.

## A. Flujo completo (biblioteca austriaca)

- [ ] **Ingesta**: `oc ingest` con un PDF nuevo. Verificar Markdown legible.
- [ ] **Normalización**: `oc normalize`. Verificar que desaparecen numeraciones de página.
- [ ] **Validación**: `oc validate`. Debe pasar sin errores.
- [ ] **División**: `oc split --from-index indice.txt` con 5 capítulos. Verificar `cap-01.md`..`cap-05.md`.
- [ ] **Glosario**: `oc generate glossary`. Verificar que no duplica términos.
- [ ] **Perfiles**: `oc generate profile "Friedrich A. Hayek"`. Verificar enlace a obras.
- [ ] **Citas**: `oc generate quotes --tema "intervencion estatal"`. Verificar citas textuales con página.
- [ ] **Criterio**: `oc generate criterion "Usar fuentes primarias" --nivel preferencia`. Verificar frontmatter.
- [ ] **Link manual**: `oc link la-accion-humana el-socialismo --tipo cita`. Verificar frontmatter.
- [ ] **Candidatos**: `oc detect-candidates`. Verificar `_meta/candidates.json`.
- [ ] **Análisis**: `oc analyze-relations --candidates --output propuestas.json`. Verificar títulos reales.
- [ ] **Review**: `oc review-relations propuestas.json`. Aceptar 2, guardar 1, rechazar 1, salir.
- [ ] **Verify**: `oc verify la-accion-humana --confianza alto --fuente "https://mises.org"`.
- [ ] **Check-vigencia**: envejecer un documento a 2025-01-01 y ejecutar `oc check-vigencia`.
- [ ] **Stats**: `oc stats`. Verificar contadores.
- [ ] **Export**: `oc export obsidian`. Abrir en Obsidian y verificar graph view.
- [ ] **Remove**: `oc remove doc-sacrificio --cascade --yes`. Verificar borrado + purga.

## B. Casos borde

- [ ] `oc split --from-index` con índice vacío → amarillo exit 0
- [ ] `oc link` con tipo inválido → rojo exit 2
- [ ] `oc link` duplicado → amarillo "ya existe" exit 0
- [ ] `oc remove` sin `--cascade` sobre documento referenciado → rojo exit 2
- [ ] `oc verify` con `--confianza` inválido → rojo exit 2
- [ ] `oc generate criterion` duplicado → rojo exit 2

## C. UX

- [ ] ¿Mensajes de error claros?
- [ ] ¿Orden de comandos en `oc --help` lógico?
- [ ] ¿Falta `--dry-run` en algún comando?
- [ ] ¿Nombres de tipos de relación intuitivos?

## D. Multi-formato

- [ ] PDF con tablas → markitdown las convierte razonablemente
- [ ] URL con JS pesado → fallback o error claro
- [ ] TXT plano → frontmatter mínimo añadido
- [ ] PDF con footnotes → no se pierden en normalización

## E. Escalabilidad

- [ ] 100+ documentos: `oc stats` < 5s
- [ ] 100+ documentos: `oc detect-candidates` < 30s
- [ ] `oc analyze-relations --candidates` con 100 candidatos: progreso visible

## F. Agentes (MCP)

- [ ] `oc mcp` arranca sin errores
- [ ] `list_documents` devuelve lista
- [ ] `read_document("la-accion-humana")` devuelve metadata + cuerpo
- [ ] `list_criteria(nivel="obligacion")` devuelve criterios
- [ ] `search_documents("praxeología")` devuelve snippets

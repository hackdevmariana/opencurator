# Backlog de OpenCurator

Ideas validadas durante la hackathon del 2026-12-12. Priorizadas para v1.1 y v2.

## v1.1 (próximas features)

- [ ] `oc export vitepress`: exportar a formato compatible con VitePress/VuePress
- [ ] `oc ingest --from-youtube <url>`: descargar subtítulos con yt-dlp y convertir a Markdown
- [ ] Renombrador de PDFs por patrones (ej: `Thoreau → Henry David Thoreau`)
- [ ] Fix: `oc ingest <url>` no descarga bien páginas con JS pesado
- [ ] Campo `tipo_evidencia` en schema de fuente (7 valores: scientific, institutional, regulatory, expert, practitioner, commercial, anecdotal)
- [ ] Localizadores en `oc generate quotes` (#p=, #t=, #sec=)
- [ ] Campo `id_canonico` opcional (S-XXXXXX)

## v1.1 - Mejoras de UX en rename-pdfs

- [ ] `oc rename-pdfs` debe aceptar archivos individuales además de directorios
      (caso: PDF suelto descargado de un blog)
- [ ] Soporte para co-autoría: `entidad: "Autor A y Autor B"` con variantes
      individuales. Caso real: Julian Adorney y Matt Palumbo escriben juntos.
- [ ] `oc generate profile` con `--add-variantes` que no regenere el cuerpo
      (solo toca frontmatter). Evita perder curaduría manual.

## oc extract-citations — Notas al pie como grafo de conocimiento

**Estado:** Idea validada en hackathon (2026-12-14) · Pendiente de spec OpenSpec
**Prioridad:** Alta (candidato a capítulo del libro)
**Depende de:** `oc triage`, `oc enrich-profiles`, formato de footnotes en ingesta

### Problema observado
Los PDFs académicos contienen notas al pie que son conocimiento estructurado
curado por el autor (citas, referencias cruzadas, "Ob. cit.", "Ibidem").
Al ingerirlos con markitdown/pypdf, estas notas se pierden o se convierten en
texto plano desconectado del marcador en el cuerpo.

### Visión
Un comando `oc extract-citations` que:
1. Parse las notas al pie de los documentos ingeridos (Markdown con footnotes
   `[^n]` o sección `## Notas` al final).
2. Resuelva referencias cruzadas ("Ob. cit." → nota anterior, "Ibidem" → misma
   obra que la anterior).
3. Extraiga autores citados → enriquezca `_meta/perfiles/<autor>.md`.
4. Extraiga obras citadas → alimente `## Obras mencionadas` de esos perfiles.
5. Construya aristas de citación navegables: artículo → cita → libro → autor.

### Obstáculos técnicos identificados
- **Parsing de layout**: markitdown/pypdf no preservan bien la conexión
  marcador↔nota en PDFs con layout complejo. Las notas aparecen como líneas
  sueltas al final de la página, ya desconectadas.
- **Referencias cruzadas**: "Ob. cit.", "Ibidem", "loc. cit.", "op. cit."
  requieren heurística de resolución contextual (no es un simple regex).
- **Normalización de citas**: un mismo autor puede aparecer como
  "Menéndez Pidal", "Ramón Menéndez Pidal", "R. Menéndez Pidal" → requiere
  matching fuzzy contra perfiles existentes.

### Decisión de formato (implementar ahora)
OpenCurator debe preferir footnotes `[^n]` sobre bloques planos al final.
Cuando la extracción no pueda reconstruir los marcadores, dejar las notas en
una sección `## Notas` al final del documento. Preservar, no perder.

### Conexión con el libro
Capítulo candidato: *"El conocimiento heredado: cómo las notas al pie de un
artículo de 1958 se re-coordinan, setenta años después, en un grafo que
cualquier lector puede seguir."*

Es la materialización de la tesis de Hayek: el conocimiento disperso en las
notas al pie de miles de artículos se hace navegable sin destruir su
estructura local. La IA no reemplaza al curador; hereda su trabajo.

### Casos de prueba reales (hackathon 2026-12-13)
- Artículo sobre Las Casas y Vitoria con notas (4)-(8) citando a Menéndez Pidal,
  Fernández de Oviedo, Tamayo. Incluye "Ob. cit." en notas (5) y (7).
- Página 169 del PDF: ejemplo perfecto de notas al pie con referencias
  cruzadas y bibliografía completa.


## v2 (arquitectura y features avanzadas)

- [ ] Separación en 4 paquetes: `opencurator-utils`, `opencurator`, `opencurator-mcp`, `opencurator-server`
- [ ] `oc scaffold <estructura.yaml>`: generar árboles de directorios desde plantilla
- [ ] Glosarios por dominio (Economía, Religión, Tecnología)
- [ ] Ciclo de vida de Wiki-Skills (propuesta → curación → curada)
- [ ] Transcripción multipasada (limpieza → separación de hablantes → estructuración)
- [ ] Traducción asistida con citas literales intactas
- [ ] Mover `oc rename-pdfs` a `opencurator-utils` (v2)
- [ ] OCR para PDFs escaneados en `oc rename-pdfs` (pytesseract + Pillow)

## Descartado / Fuera de scope

- Copiar PDFs a directorio central: se resuelve con script bash en `scripts/organize-pdfs.sh`






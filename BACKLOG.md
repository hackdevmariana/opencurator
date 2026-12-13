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





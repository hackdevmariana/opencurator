# Backlog de OpenCurator

Ideas validadas durante la hackathon del 2026-12-12. Priorizadas para v1.1 y v2.

## v1.1 (próximas features)

- [ ] `oc export vitepress`: exportar a formato compatible con VitePress/VuePress
- [ ] `oc ingest --from-youtube <url>`: descargar subtítulos con yt-dlp y convertir a Markdown
- [ ] Renombrador de PDFs por patrones (ej: `Thoreau → Henry David Thoreau`)
- [ ] Fix: `oc ingest <url>` no descarga bien páginas con JS pesado

## v2 (arquitectura y features avanzadas)

- [ ] Separación en 4 paquetes: `opencurator-utils`, `opencurator`, `opencurator-mcp`, `opencurator-server`
- [ ] `oc scaffold <estructura.yaml>`: generar árboles de directorios desde plantilla
- [ ] Glosarios por dominio (Economía, Religión, Tecnología)
- [ ] Ciclo de vida de Wiki-Skills (propuesta → curación → curada)
- [ ] Transcripción multipasada (limpieza → separación de hablantes → estructuración)
- [ ] Traducción asistida con citas literales intactas

## Descartado / Fuera de scope

- Copiar PDFs a directorio central: se resuelve con script bash en `scripts/organize-pdfs.sh`

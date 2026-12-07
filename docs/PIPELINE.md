# Ingestion Pipeline

This document describes the step-by-step process of ingesting a document
into OpenCurator, from raw file to validated Markdown with YAML frontmatter.
After ingestion, two curation commands (`oc normalize` and `oc checknames`)
prepare the documents for review; see [Post-Ingest Curation](#post-ingest-curation).

## Overview

```text
Raw File (PDF/URL)
    |
    v
[1. Conversion] -> Markdown body + raw text
    |
    v
[2. Raw Storage] -> raw/<hash>.md (preserved for audit)
    |
    v
[3. Metadata Extraction] -> LLM proposes title, author, tags, summary, concepts
    |
    v
[4. Assembly] -> Combine body + metadata + source info
    |
    v
[5. Validation] -> Pydantic enforces schema
    |
    v
[6. Output] -> 00_inbox/<id>.md
    |
    v
[7. Normalize] -> Clean body (line breaks, hyphenated splits, page numbers)
    |
    v
[8. Checknames] -> Review file names and sync frontmatter ids
```

## Step 1: Conversion

### PDF Conversion
Tool: markitdown (Microsoft)

```python
from markitdown import MarkItDown

result = MarkItDown().convert("document.pdf")
markdown_body = result.text_content
```

Output: Clean Markdown text with headings, paragraphs, and basic formatting.

Limitations:
- Complex tables may not convert perfectly
- Images are not extracted (only text)
- Page numbers and headers/footers may appear in text

### URL Conversion
Tool: trafilatura

```python
import trafilatura

downloaded = trafilatura.fetch_url(url)
raw_text = trafilatura.extract(downloaded)
```

Output: Main content of the webpage, stripped of navigation, ads, etc.

## Step 2: Raw Storage

Before any LLM processing, we save the raw extracted text:

```python
hash_crudo = guardar_crudo(raw_text, "raw/")
```

This function:
1. Computes SHA-256 hash of the raw text
2. Writes text to raw/<hash>.md
3. Returns the hash string (e.g., "sha256:abc123...")

Purpose:
- Preserves the exact text that was processed
- Enables audit trail (what did the LLM see?)
- Idempotent: same text always produces same filename

## Step 3: Metadata Extraction

### Golden Window Strategy

For large documents, we do not send the entire text to the LLM. Instead:

```python
# First 4000 characters: title and author (always at the start)
texto_portada = raw_text[:4000]

# First 15000 characters: summary and concepts
texto_para_resumen = raw_text[:15000]
```

Why this works:
- Title and author are always on the first page
- Summary and concepts can be extracted from introduction/prologue
- Avoids LLM distraction from back-matter (publisher catalogs, etc.)
- Reduces token usage and processing time

### LLM Prompt

The prompt asks the LLM to return a JSON object with these fields:

```json
{
  "titulo": "Document Title",
  "autor": ["Author Name"],
  "tags": ["tag1", "tag2"],
  "resumen": "Brief summary in 2-3 sentences",
  "conceptos": ["concept1", "concept2"]
}
```

Key instructions:
- Return ONLY valid JSON, no markdown code blocks
- Ignore back-matter (publisher catalogs, indexes, credits)
- Focus on the actual content for summary and concepts

### JSON Enforcement

At the API level (Ollama), we set `"format": "json"` to force valid output.

As a fallback, we clean the response with regex:
1. Extract content between ```json and ```
2. Find first { and last }
3. Parse with json.loads

If parsing fails, we raise ValueError with the first 300 characters
of the raw response for debugging.

## Step 4: Assembly

We combine all pieces into a DocumentoMetadata instance:

```python
doc = ensamblar_documento(
    cuerpo=markdown_body,
    metadatos_propuestos=llm_response,
    fuente_original={
        "id": generate_id(filename),
        "tipo": "pdf",
        "archivo_original": "document.pdf",
        "hash_original": hash_del_archivo_original
    },
    procesamiento={
        "herramienta": "markitdown",
        "fecha_conversion": datetime.now(timezone.utc)
    },
    generacion={
        "proveedor": "ollama",
        "modelo": "qwen2.5:7b",
        "fecha": datetime.now(timezone.utc),
        "prompt_id": "metadata-extractor",
        "prompt_version": "1.0"
    }
)
```

The assembler:
- Generates id from title (slug format)
- Computes hash_cuerpo from markdown body
- Sets fecha_creacion and fecha_modificacion to UTC now
- Sets revision.estado to "borrador"
- Sets vigencia.estado to "vigente"
- Normalizes tags and concepts to slugs (lowercase, hyphens)

## Step 5: Validation

Pydantic validates the assembled document against the schema:

```python
# This happens automatically in ensamblar_documento
doc = DocumentoMetadata(**data)
```

Validation rules:
- id must be a valid slug (lowercase, numbers, hyphens)
- hash_cuerpo must match SHA-256 format
- If revision.estado is "verificado", must have hash_aprobado and aprobado_por
- All dates must be valid ISO 8601
- Extra fields are forbidden (extra="forbid")

If validation fails, a ValidationError is raised and the command exits
with code 2, showing a clear error message.

## Step 6: Output

The validated document is written to 00_inbox/<id>.md:

```python
contenido = doc.to_markdown(markdown_body)
Path(f"00_inbox/{doc.id}.md").write_text(contenido, encoding="utf-8")
```

The to_markdown method:
1. Serializes the Pydantic model to YAML (excluding None values)
2. Wraps it in --- delimiters (frontmatter)
3. Appends the Markdown body with a # Title heading

## Post-Ingest Curation

Ingestion stores the body exactly as the converter produced it, so PDF
conversions often keep artificial line breaks and page numbers. Two commands
clean the project before human review. The normative behaviour of both is
specified in
[openspec/specs/cli-layer/spec.md](../openspec/specs/cli-layer/spec.md).

### Stage 7: `oc normalize`

Cleans only the body — the frontmatter is never rewritten and fenced code
blocks are never modified. Three rules are available:

- Artificial line breaks: joins lines that were split mid-sentence.
- Hyphenated splits: rejoins words broken as `exam-\nple`.
- Page numbering: removes lines that consist only of numbers.

`--page-numbering` or `--line-breaks` restrict the run to a single rule;
`--dry-run` prints a unified diff instead of writing. After rewriting a body,
the command recalculates `hash_cuerpo`, so the integrity check stays valid.
Files without valid frontmatter are reported and skipped, and the run ends
with `Archivos procesados: N · Modificados: M`.

Exit codes: 0 on success, 2 when the path does not exist.

```bash
oc normalize
oc normalize 00_inbox/my-document.md
oc normalize --line-breaks --dry-run
```

### Stage 8: `oc checknames`

Interactive review of file names, one document at a time, showing a preview
of the body. For each file the menu offers: keep the current name, rename
from scratch, edit the current name, skip the file, or quit.

- Rejects empty names, names containing `()[]{}\/#?*:'"<>|`, names ending in
  a space or an underscore, and (when renaming from scratch) a name equal to
  the current one.
- Renames the file and rewrites the frontmatter `id:` so it matches the new
  slug.
- `--directory` reviews the direct `.md` children of one directory,
  `--limit` reviews only the first N files, and `--dry-run` prints the planned
  changes without touching anything.
- Requires an interactive terminal.

Exit codes: 0 on normal completion, 2 when there is no interactive terminal,
the directory does not exist, or `--limit` is lower than 1.

```bash
oc checknames
oc checknames --directory 10_docs --limit 5
```

## Performance

Typical processing times (Qwen 2.5:7b, 100% GPU):
- Small article (10 pages): 5-10 seconds
- Medium book (100 pages): 15-20 seconds
- Large book (500+ pages): 30-40 seconds

The bottleneck is LLM inference, not PDF conversion or file I/O.

## Error Handling

At each step, errors are handled gracefully:

| Step | Possible Errors | Handling |
|------|----------------|----------|
| Conversion | File not found, corrupted PDF | Raise OSError, exit code 2 |
| Raw Storage | Permission denied | Raise OSError, exit code 2 |
| Metadata Extraction | LLM timeout, invalid JSON | Raise ValueError, exit code 2 |
| Assembly | Missing required fields | Raise ValueError, exit code 2 |
| Validation | Schema violation | Raise ValidationError, exit code 2 |
| Output | Permission denied | Raise OSError, exit code 2 |

All errors are caught by the CLI layer and displayed as red messages
without Python tracebacks.

## Batch Processing

When ingesting a directory, the pipeline runs sequentially for each file:

```python
for pdf_file in Path(directory).glob("*.pdf"):
    process_single_pdf(pdf_file)
```

A Rich progress table shows the status of each file:
- Filename
- Generated ID
- Extracted title
- Status (success/error)

If one file fails, processing continues with the next file.
The final summary shows totals (ingested vs errors), and the command exits
with code 1 when at least one file failed (code 0 when all succeeded).

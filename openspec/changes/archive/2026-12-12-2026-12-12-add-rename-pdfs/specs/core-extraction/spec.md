## ADDED Requirements

### Requirement: the core MUST extract PDF metadata with the LLM
The core package `core.extraction` MUST provide
`extraer_metadatos_pdf(ruta, llm)`, a side-effect-free function that never
renames, moves or writes files. It MUST read the plain text of the first
three pages of the PDF at `ruta`, build a prompt requesting a strict JSON
object `{"autor": "...", "titulo": "..."}`, call `llm.generar(prompt)` and
parse the reply. When both fields are non-empty strings it MUST return a
frozen `ExtraccionPdf` dataclass with `autor` and `titulo`, ignoring any
extra key. When the PDF yields no text, the reply is not valid JSON, or any
field is missing, empty or not a string, it MUST raise `ErrorExtraccion` —
a subclass of `ValueError` carrying a `motivo` of `sin_texto`,
`json_invalido` or `campos_vacios` — never returning a silent empty result.
Failures raised by the LLM transport itself MUST propagate unchanged (plain
`ValueError`, not wrapped) so callers can tell a bad file from a dead LLM.

#### Scenario: valid JSON returns the extraction
- **WHEN** the LLM replies `{"autor": "Gabriel García Márquez", "titulo": "Cien años de soledad"}` for a readable PDF
- **THEN** an `ExtraccionPdf` with those values is returned and no file is written, renamed or moved

#### Scenario: invalid JSON raises ErrorExtraccion
- **WHEN** the LLM replies with conversational prose instead of JSON
- **THEN** `ErrorExtraccion` with `motivo="json_invalido"` is raised and it is still a `ValueError`

#### Scenario: empty fields raise ErrorExtraccion
- **WHEN** the LLM replies `{"autor": "", "titulo": "Cien años de soledad"}`
- **THEN** `ErrorExtraccion` with `motivo="campos_vacios"` is raised

#### Scenario: a PDF without text never reaches the LLM
- **WHEN** the PDF is a scan and the first three pages yield no text
- **THEN** `ErrorExtraccion` with `motivo="sin_texto"` is raised and `llm.generar` is never called

#### Scenario: transport failures propagate unchanged
- **WHEN** `llm.generar` raises `ValueError` because Ollama is unreachable
- **THEN** that same exception propagates out of `extraer_metadatos_pdf` without being wrapped in `ErrorExtraccion`

### Requirement: the core MUST build the proposed filename from author and title
`construir_nombre_pdf(autor, titulo)` MUST be a pure function that strips
accents while keeping the original letter case, removes characters unsafe
for filenames, converts whitespace runs to `_`, trims `_` from the ends of
each part, joins the parts with `__` and appends `.pdf`.

#### Scenario: accents and spaces become a portable name
- **WHEN** it is called with `Gabriel García Márquez` and `Cien años de soledad`
- **THEN** it returns `Gabriel_Garcia_Marquez__Cien_anos_de_soledad.pdf`

#### Scenario: letter case is preserved
- **WHEN** it is called with `Murray N. Rothbard` and `La inflación como impuesto`
- **THEN** the returned name keeps the original uppercase and lowercase letters (`Murray_N_Rothbard__La_inflacion_como_impuesto.pdf`)

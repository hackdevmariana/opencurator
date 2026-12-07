## ADDED Requirements

### Requirement: the CLI MUST expose a checknames command
`oc checknames` MUST review every `.md` file in `00_inbox/` and `10_docs/`
(or only the directory given with `--directory`) and, for each file, MUST show
a separator, the file name, a Rich `Panel` with the body (frontmatter removed
and at most `max(1, shutil.get_terminal_size().lines - 10)` lines, marking a
truncation with `…`) and a numbered menu: `[1]` keep the current name, `[2]`
change it completely, `[3]` edit the current name, `[4]` skip the file, `[5]`
exit the command. The choice MUST be read with `rich.prompt.Prompt.ask`
restricted to `1`-`5`. Option 2 MUST ask `Nuevo nombre (sin extensión .md):`
and option 3 MUST ask for the current name with the current name as default.
A new name MUST be rejected when it is empty, contains any of
`()[]{}\/#?*:'"<>|` or ends in a space or an underscore; a trailing `.md`
MUST be stripped and the prompt MUST repeat until a valid name is given. The
"same as current name" error MUST apply only to option 2; in option 3 an empty
answer (accepting the default) or the unchanged current name MUST count as a
maintained name and MUST NOT be treated as an error. When the target file
already exists the command MUST ask whether to overwrite (defaulting to no)
and MUST ask for another name when the answer is no. Renaming MUST happen
only after validation and MUST also rewrite the frontmatter `id:` with
`slugificar` of the new file stem so both stay consistent. `--dry-run` MUST
show `Se renombraría: <origen> → <destino>` and `Se actualizaría también el
id del frontmatter: <id_actual> → <id_nuevo>` without touching the filesystem,
`--limit N` MUST review only the first N files (N < 1 is an execution error)
and `--directory` MUST review a single directory (a missing directory is an
execution error). When stdin is not a TTY the command MUST print a red error
and exit 2 before reading any document. A final panel MUST summarize
`Archivos revisados`, `Nombres mantenidos`, `Nombres cambiados`, `Nombres
modificados` and `Archivos saltados`; the command MUST exit 0 on a normal run,
including option `[5]`.

#### Scenario: a file preview and menu are shown
- **WHEN** `oc checknames --limit 1` runs on an interactive terminal with one
  Markdown document
- **THEN** the file name, the beginning of its body inside a panel and the five
  numbered options are displayed

#### Scenario: option 1 keeps the current name
- **WHEN** the user answers `1`
- **THEN** the file is not renamed, the next file is reviewed and the summary
  counts one maintained name

#### Scenario: option 2 renames the file
- **WHEN** the user answers `2` and then a valid new name
- **THEN** the file is renamed to `<name>.md` and the summary counts one changed
  name

#### Scenario: option 3 edits the current name
- **WHEN** the user answers `3` and edits the name offered as default
- **THEN** the file is renamed to the edited name and the summary counts one
  modified name

#### Scenario: option 3 with Enter keeps the current name
- **WHEN** the user answers `3` and accepts the default (Enter) or types the
  current name unchanged
- **THEN** the file is not renamed, no error is shown and the summary counts
  one maintained name

#### Scenario: renaming syncs the frontmatter id
- **WHEN** a file is renamed to `Nuevo Nombre`
- **THEN** the frontmatter `id:` becomes `nuevo-nombre` and the summary counts
  the change

#### Scenario: option 4 skips the file
- **WHEN** the user answers `4`
- **THEN** the file is left untouched and the summary counts one skipped file

#### Scenario: option 5 exits the command
- **WHEN** the user answers `5`
- **THEN** no further files are reviewed and the summary is displayed

#### Scenario: invalid names are rejected and asked again
- **WHEN** the user enters an empty name, `malo(1)` or a name ending in `_`
- **THEN** a red error explains the problem and the name is requested again

#### Scenario: an existing target asks before overwriting
- **WHEN** the chosen name already exists and the user rejects overwriting
- **THEN** the file is not renamed and a new name is requested

#### Scenario: --dry-run does not rename
- **WHEN** `oc checknames --dry-run` runs and the user chooses to change a name
- **THEN** the original file stays untouched and the intended rename is
  displayed

#### Scenario: --limit reviews only the first N files
- **WHEN** `oc checknames --limit 2` runs on a project with more documents
- **THEN** only the first two files are reviewed

#### Scenario: --directory reviews a single directory
- **WHEN** `oc checknames --directory 10_docs` runs
- **THEN** only the Markdown files of that directory are reviewed

#### Scenario: a non-interactive stdin fails clearly
- **WHEN** stdin is not a TTY
- **THEN** a red error is printed and the exit code is 2

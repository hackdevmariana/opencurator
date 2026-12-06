# Tasks: improve-profile-quality

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y deltas de core-generation y cli-layer
- [x] 1.2 Validar con `openspec validate improve-profile-quality --strict`

## 2. Lógica pura (`core/generation/profile.py`)

- [x] 2.1 Truncar el contexto a 2000 caracteres con el marcador del glosario
- [x] 2.2 Rechazar secciones con CJK (placeholder + fallo) reutilizando `_contiene_cjk`
- [x] 2.3 Añadir modo rápido de una sola llamada (`rapido=True`)
- [x] 2.4 Añadir la instrucción «solo en español» a los prompts
- [x] 2.5 Renderizar frontmatter YAML con `entidad`, `generado` y `obras` (`origen: ia`)

## 3. CLI (`cli/main.py`)

- [x] 3.1 Añadir `--quick` a `generate profile` y ajustar la barra de progreso

## 4. Tests

- [x] 4.1 Contexto truncado en las llamadas del perfil
- [x] 4.2 Sección con CJK → placeholder y fallo reportado
- [x] 4.3 Modo rápido: una sola llamada y tres secciones
- [x] 4.4 Frontmatter YAML con `origen: ia` por obra y `# Perfil:` debajo
- [x] 4.5 CLI `--quick` con una sola llamada

## 5. Verificación

- [x] 5.1 `.venv/bin/python -m pytest tests/ -q` en verde
- [x] 5.2 `openspec validate improve-profile-quality --strict`
- [x] 5.3 Smoke real de `oc generate profile` y `--quick`

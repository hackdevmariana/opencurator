# Tasks: add-glossary-reliability

## 1. Artefactos

- [x] 1.1 Crear proposal.md, design.md, tasks.md y los tres deltas de spec
- [x] 1.2 Validar con `openspec validate add-glossary-reliability --strict`

## 2. Contexto del glosario (`core/generation/glossary.py`)

- [x] 2.1 Añadir `truncar_contexto` (≤ 2000 con marcador) y `construir_contexto_minimo` (título + resumen)
- [x] 2.2 En `generar_definiciones`: truncar el contexto y reintentar una vez con contexto mínimo si la definición limpia mide menos de 20 caracteres
- [x] 2.3 Añadir `parsear_glosario` (clave por slug; ignora variantes y marcador de documento único)

## 3. Provider (`core/llm/ollama.py`)

- [x] 3.1 Timeout explícito de 60 s
- [x] 3.2 Reintento único con `time.sleep(2)` ante timeout o status ≥ 500; propagar `ValueError` tras el segundo fallo; sin reintento para 4xx/ConnectError

## 4. CLI (`cli/main.py`)

- [x] 4.1 Opción `--retry-failed` en `generate glossary`: leer el glosario, conservar definiciones válidas y regenerar solo pendientes (placeholder o ausentes)
- [x] 4.2 Códigos: 2 si falta el glosario, 0 sin fallidos, 1 si quedan fallos; resumen del reintento

## 5. Tests

- [x] 5.1 Truncado: 5000 → ≤ 2000 con marcador; contexto corto intacto; prompt capturado truncado
- [x] 5.2 Reintento mínimo: primera respuesta vacía → segunda con solo títulos/resúmenes; doble fallo → placeholder
- [x] 5.3 Ollama: 500→200 y timeout→200 reintentan con `sleep(2)`; 500→500 y timeout→500 propagan; 400 no reintenta
- [x] 5.4 `--retry-failed`: 3 placeholders → 3 llamadas y definición válida conservada; sin archivo → exit 2; sin fallidos → exit 0
- [x] 5.5 Ajustar el test existente de 500 para parchear `time.sleep` (sin cambiar aserciones)

## 6. Verificación

- [x] 6.1 `.venv/bin/python -m pytest tests/ -q` en verde
- [x] 6.2 `openspec validate add-glossary-reliability --strict`

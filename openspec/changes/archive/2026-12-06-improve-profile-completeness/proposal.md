## Why

El perfil de "Murray N. Rothbard" (250 menciones en 26 documentos) solo lista 1
obra y tiene un resumen pobre, aunque la biblioteca contiene al menos 6 libros
suyos. Los prompts actuales no exigen exhaustividad, el contexto se corta a 2000
caracteres y las obras dependen únicamente del LLM, que omite títulos que sí
están en los metadatos de los documentos.

## What Changes

- Los prompts de resumen, ideas clave, obras (y el del modo `--quick`) exigen
  exhaustividad: resumen biográfico/intelectual de 4-5 frases con años,
  nacionalidad, escuela, rol y obras; ideas específicas (5-7 bullets) en lugar de
  genéricas; todas las obras con título completo, sin duplicados y con la nota
  `(¿autoría incierta?)` cuando proceda.
- El contexto de los perfiles se trunca a 3000 caracteres (el glosario sigue en
  2000).
- Nueva extracción determinista de obras desde los metadatos
  (`extraer_obras_de_metadatos`): documentos donde la entidad es autora y fuentes
  citadas de las que es autora.
- Las obras del LLM se combinan con las de metadatos sin duplicados; cada obra
  del frontmatter YAML lleva `origen: ia` o `origen: metadatos`.

## Capabilities

### New Capabilities
- Ninguna.

### Modified Capabilities
- `core-generation`: requisitos de secciones del perfil (contexto 3000,
  exhaustividad de prompts, obras deterministas combinadas) y formato del
  frontmatter (origen por obra).

## Impact

- Modificados: `core/generation/profile.py`, `cli/main.py`,
  `tests/core/generation/test_profile.py`, `tests/cli/test_generate_profile.py`.
- Sin cambios de esquema ni dependencias. Se conservan el rechazo CJK, la
  instrucción de solo español y el modo `--quick`.
- Los perfiles ya generados no se migran; se regeneran al ejecutar el comando.

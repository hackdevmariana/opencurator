## Context

El perfil se genera con tres llamadas independientes (o una en `--quick`), un
contexto truncado a 2000 caracteres y obras que provienen solo de la respuesta
del LLM. En la práctica el modelo omite obras que el frontmatter ya declara:
cuando la entidad es autora de un documento, su `titulo` es una obra conocida, y
lo mismo ocurre con las `fuentes` cuyo `autor` la incluye.

## Goals / Non-Goals

**Goals**
- Forzar exhaustividad en las respuestas del LLM mediante instrucciones
  explícitas (mínimos, especificidad, títulos completos, nota de autoría dudosa).
- Dar más contexto a los perfiles (3000 caracteres) sin alterar el glosario.
- Garantizar una base determinista de obras desde los metadatos.
- Marcar el origen de cada obra en el YAML para verificación humana.

**Non-Goals**
- Convertir los mínimos (4-5 frases, 5-7 bullets) en validación dura: el modelo
  los incumple a menudo y un fallo de sección degradaría el perfil a placeholder.
- Filtrar CJK las obras provenientes de metadatos (son títulos reales).
- Migrar perfiles ya escritos.

## Decisions

### Prompts exhaustivos conservando los anclajes
Se fusiona el texto de exhaustividad con el contrato JSON existente y con las
frases que los dobles de test usan para despachar respuestas: "introducción de
un perfil", "ideas clave", "obras" y "perfil rápido". Así los tests actuales
siguen siendo válidos sin tocar los dobles. La exhaustividad se aplica también
al prompt del modo `--quick`. La instrucción "Responde ÚNICAMENTE en español" se
mantiene en los cuatro prompts.

### Contexto de 3000 caracteres
`LIMITE_CONTEXTO_PERFIL = 3000` y `truncar_contexto(contexto, limite=...)`, que
ya acepta el límite. El glosario conserva su valor por defecto de 2000.

### Obras deterministas desde metadatos
`extraer_obras_de_metadatos(entidad, documentos)` añade `doc.titulo` cuando la
entidad aparece en `doc.autor`, y `fuente.titulo` cuando aparece en
`fuente.autor`; se ignoran títulos nulos. La comparación usa `_normalizar`
(insensible a mayúsculas y tildes) en lugar de `lower()` para cubrir variantes.

### Combinación sin duplicados y origen por obra
`secciones["obras"]` pasa a ser una lista de `{"titulo", "origen"}`. La base son
las obras de metadatos (ordenadas, `origen: metadatos`); se añaden las del LLM
cuya clave `slugificar(titulo)` no exista todavía (`origen: ia`). Si una obra
aparece en ambos orígenes, gana la de metadatos. Sin obras se conserva el
marcador `SIN_OBRAS`. La combinación se aplica en modo normal y en `--quick`; si
el LLM falla en obras, la sección muestra las de metadatos y el fallo se
reporta igual.

### Renderizado
La sección visible pinta solo el título; el frontmatter YAML respeta el `origen`
de cada obra en lugar de forzar `ia`.

## Risks / Trade-offs

- Los mínimos no se validan: un modelo perezoso puede seguir dando respuestas
  cortas. Se acepta para no convertir cada infracción en un fallo de sección.
- `origen: metadatos` solo cubre autores declarados en el frontmatter; las obras
  mencionadas solo en el cuerpo dependen del LLM.
- El contexto de 3000 aumenta el tiempo de inferencia por sección.

## Context

`extraer_obras_de_metadatos` compara `entidad_norm in _normalizar(autor)`, y
`buscar_menciones` compila un patrón con los tokens de `_normalizar(entidad)`
separados por `\s+`. Ninguno tolera "Murray N. Rothbard" frente a "Murray
Rothbard", ni "Ludwig von Mises" frente a "Ludwig Mises", aunque ambos pares
designan a la misma persona.

## Goals / Non-Goals

**Goals**
- Igualar variantes habituales de nombres de persona en la extracción de obras.
- Extender la misma tolerancia a la búsqueda de menciones (metadatos, cuerpo y
  fragmentos).
- No cambiar en ningún caso cómo se muestran los nombres ni los títulos.

**Non-Goals**
- Desambiguar homónimos o alias que no compartan tokens.
- Cambiar el formato del perfil, el truncado o los prompts.

## Decisions

### Normalización específica de autores
`_normalizar_autor` aplica en orden: minúsculas; NFKD a ASCII (quita tildes);
eliminación de iniciales sueltas con el regex `\b[a-z]\.(?=\s|$)|\b[a-z]\b`
(la variante ingenua `\b[a-z]\.?\b` deja el punto suelto tras "N." y haría
fallar la igualdad); eliminación de partículas; colapso de espacios. No se
reutiliza `_normalizar` porque este conserva iniciales y partículas.

### Subconjunto de tokens en la extracción
`_coincide_autor(entidad_norm, autor_norm)` compara conjuntos de tokens
(separando también por guiones) y exige `entidad ⊆ autor`. Así "Mises" casa con
"Ludwig von Mises", igual que hacía la subcadena anterior, y "Murray N.
Rothbard" casa con "Murray Rothbard". La dirección única evita que un autor
abreviado ("Murray") haga coincidir a una entidad con nombre completo.

### Patrón de menciones tolerante
`_compilar_patron` construye, entre tokens consecutivos de la entidad
normalizada, el hueco
`(?:[\s-]+(?:(?:[a-z]\.?|von|de|...)[\s-]+)*)`: espacios o guiones más
iniciales/partículas opcionales. Se mantienen los límites `(?<!\w)` y `(?!\w)`
para que "Luis" no case con "Luisa" y para contar ocurrencias como hasta ahora.

## Risks / Trade-offs

- Un hueco que admite partículas podría casar una frase como "Murray y
  Rothbard"; es un falso positivo improbable en nombres y no afecta al recuento
  más allá de una ocurrencia.
- Entidades compuestas solo por iniciales quedan sin tokens: el patrón devuelve
  `None` y no hay menciones, igual que una entidad vacía.

## Migration Plan

Sin migración: los perfiles se regeneran con el comando. Rollback = revertir
`profile.py` y los tests.

## Open Questions

Ninguna.

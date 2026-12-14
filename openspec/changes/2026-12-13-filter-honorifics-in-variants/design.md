# Design: filter-honorifics-in-variants

## Context
`generar_variantes_automaticas("Roy A. Childs, Jr.")` devuelve hoy
`["Jr.", "Roy A. Childs, Jr.", "Roy Childs, Jr.", "roy a. childs, jr.",
"ROY A. CHILDS, JR."]` (la regla "solo apellido" toma el último token). `Jr.` es
un sufijo que puede pertenecer a muchos autores, así que como variante suelta
produce falsos positivos.

## Decisions

1. **Blocklist en la función pura**: constante de módulo
   `HONORIFICOS = frozenset({"Jr.", "Sr.", "Dr.", "II", "III", "IV", "Esq.",
   "PhD", "MD"})` con un matcher ` _es_honorifico(token)` que compara
   `token.strip().casefold().rstrip(".")` contra las claves normalizadas
   (`{"jr","sr","dr","ii","iii","iv","esq","phd","md"}`). Es tolerante a la
   ausencia/presencia del punto (`Jr`/`Jr.`) y al case, y no toca la forma
   original.
2. **Sin caída al penúltimo token**: cuando el último token es honorífico se
   ignora la variante "solo apellido" (seguridad sobre heurística). Para no
   perder variantes útiles se añaden dos reglas explícitas solo en ese caso:
   - apellido compuesto = unión de los dos últimos tokens (`Childs, Jr.`), solo
     si hay ≥ 3 tokens;
   - variantes derivadas ("inicial", "sin segundo nombre", "sin partículas") se
     calculan sobre los tokens sin el sufijo, limpiando la coma final que dejaba
     pegada al apellido base (`Childs,` → `Childs`).
3. **Filtro final (red de seguridad)**: antes de ordenar se descarta cualquier
   entrada cuya forma normalizada (casefold + sin punto final) sea un
   honorífico. No reescribe el nombre canónico ni las variantes completas; solo
   elimina entradas sueltas iguales a un honorífico.
4. **Alcance mínimo**: solo `core/generation/profile.py`. `mergear_variantes`,
   `renderizar_markdown`, la CLI y los perfiles existentes no cambian (las
   variantes declaradas a mano se respetan).

## Risks / Trade-offs
- **Falsos negativos aceptados**: un autor cuyo apellido real sea exactamente un
  honorífico (caso inexistente en la práctica) quedaría vacío; preferible a un
  falso positivo masivo.
- **Solo último token**: no se inspeccionan honoríficos intermedios ni
  honoríficos compuestos raros; la blocklist cubre los sufijos observados.
- **No toca datos existentes**: los perfiles ya generados conservan sus
  variantes; el nuevo filtrado solo afecta a generaciones futuras.

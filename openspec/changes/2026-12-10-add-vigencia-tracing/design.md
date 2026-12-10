# Design: add-vigencia-tracing

## Context
`VigenciaMetadata` (schemas/revision.py) solo tiene `estado`
(vigente|requiere_revision|obsoleto, default vigente), `fecha_revision_recomendada`
y `motivo`. No hay rastro de cuándo ni quién verificó un documento ni de cuándo
caduca. La trazabilidad que pide Luis convierte la vigencia de una etiqueta
estática en un hecho datado y atribuible, y `documentos_vencidos` lo hace
visible (CLI + stats). Todo el cálculo es determinista y sin LLM.

## Goals / Non-Goals

**Goals:**
- Trazabilidad en el schema: cuándo, quién, con qué confianza y hasta cuándo.
- Detección pura de documentos vencidos/caducados con orden determinista.
- `oc verify` como única vía de escritura de la trazabilidad (patrón
  `añadir_nota`: core puro, CLI delgada).
- Visibilidad en `oc check-vigencia` y en `oc stats`.

**Non-Goals:**
- Verificación automática o programada; recordatorios; MCP (no se pidió).
- Cambiar `oc validate` o el flujo de `revision.estado`.
- Migrar documentos existentes (los campos nuevos son None por defecto).

## Decisions

1. **Validación cruzada acotada a la trazabilidad** (aprobado): el
   `model_validator` solo dispara si `estado == "vigente"` y
   `fecha_verificacion is None` y alguno de `verificado_por`,
   `fuente_verificacion`, `nivel_confianza` o `caduca_en` está presente →
   error que nombra `fecha_verificacion`. Motivo: el default literal
   `estado="vigente"` sin fecha existe en TODOS los documentos actuales;
   aplicar la regla sin más rechazaría la base entera. `estado` en
   `obsoleto`/`requiere_revision` conserva el contexto sin exigir fecha.
2. **Capability `revision-schema`** (aprobado): ahí viven ya todos los
   requisitos de `VigenciaMetadata`; `documento-schema` no cambia (su
   requisito —el default de `vigencia`— sigue intacto).
3. **`oc verify` es ADDED**: no existe requisito previo de `verify` (hay
   `oc validate`, que es otra cosa); no hay nada que MODIFICAR.
4. **Estados reales**: se usa el Literal actual
   `vigente|requiere_revision|obsoleto` (el mandato decía "revisar"; no se
   renombra nada).
5. **`actualizar_vigencia` vive en `core/query.py`** (mandato: core puro,
   interfaces delgadas): mismo patrón que `oc note` → `añadir_nota`. La CLI
   solo parsea argumentos y renderiza.
6. **Config `curador`**: `AppConfig` gana `curador: Optional[str] = None`
   (obligatorio declararlo por `extra="forbid"`). `--verificador` default =
   `slugificar(curador)` si el config existe, lo define y slugifica a no
   vacío; si no → `"manual"` (config ausente/ilegible NUNCA falla el
   comando).
7. **`documentos_vencidos`**: solo documentos con `fecha_verificacion`;
   `dias = (ahora - fecha).days` con `ahora` default UTC actual y fecha naive
   tratada como UTC; se devuelven los que **superan** `dias_max` (`>`,
   estricto — un documento exactamente en el umbral NO entra); orden
   `dias` desc, `id` asc; sin proyecto → `FileNotFoundError` con `oc init`;
   cero escrituras.
8. **`vigencia_caducada`**: solo exige `caduca_en` presente y
   `caduca_en <= ahora`; `dias_desde_verificacion` es `None` si no hay fecha;
   orden `dias` desc con `None` al final, luego `id` asc.
9. **`DocumentoVencido` gana `verificado_por: Optional[str]`** (desvío
   vetable de la lista de campos del mandato): la tabla de `check-vigencia`
   pide la columna "Verificado por" y el dataclass no la traía.
10. **`--caduca-en YYYY-MM-DD`** se guarda como fin de día UTC
    (`23:59:59`) para que el documento siga vigente durante su propio día de
    caducidad; la comparación es la pedida: `caduca_en <= ahora`.
11. **`verify` siempre escribe** `fecha_verificacion=ahora UTC`,
    `estado="vigente"`, `nivel_confianza` (default `medio`) y
    `verificado_por` (default config/`manual`); `fuente_verificacion` y
    `caduca_en` **solo si se pasan** (si no, conservan el valor previo —
    lectura literal de "si se da").
12. **`Estadisticas.vencidos`** = número que devolvería
    `documentos_vencidos(base)` (umbral 180), más
    `vencidos_por_confianza: dict[str, int]` (None → `sin_verificar`, orden
    por nivel ascendente). El desglose vive en core (no en la CLI) para que
    el panel solo renderice lo devuelto por `estadisticas`, tal como exige el
    requisito base de stats. La tabla `Por nivel de confianza` del panel
    (aprobado) desglosa el `nivel_confianza` de los **vencidos**.
13. **Mensajes**: éxito `✓ Documento '<id>' verificado (confianza: <nivel>)`;
    vacío `✓ No hay documentos vencidos`; resumen `Aviso: N documentos
    vencidos` (amarillo). Tabla `check-vigencia`: columnas `ID`, `Título`,
    `Días`, `Confianza`, `Verificado por` con `-` para None.
14. **Conflictos de archivado**: resueltos — `add-criterion-document-type`
    ya está archivado y commiteado, y su texto (línea `Criterios`, tabla por
    nivel) está en la base; los deltas MODIFIED se generan desde esa base.

## Risks / Trade-offs

- **Regla de validación acotada** → un documento escrito a mano con
  `nivel_confianza` pero sin fecha queda rechazado (ese es el objetivo); uno
  con solo `estado: vigente` no (compatibilidad). Mitigación: escenarios de
  test en ambos sentidos.
- **`--verificador` depende de un campo nuevo de config** → los proyectos
  actuales no tienen `curador`; el fallback `manual` lo hace compatible.
- **Tabla de confianza gateada por N>0** → un proyecto con trazabilidad pero
  sin vencidos no muestra la tabla (decisión aprobada; la línea
  `Vencidos: 0` sí aparece siempre).

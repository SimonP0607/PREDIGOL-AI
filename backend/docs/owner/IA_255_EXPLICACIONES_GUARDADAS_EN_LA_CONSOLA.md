# IA-255 · Las explicaciones guardadas, a la vista en la consola (solo lectura, solo dueño)

Quinto tramo de la corrección de explicaciones (encargo del 1-dic-2026). Pide UX/UI en `RESPUESTA_UX_CONTRATO_EXPLICACIONES_20261201.md`, apartado 3: una ruta de solo lectura con la explicación de un pick, y datos sintéticos etiquetados para las tres variantes del lienzo.

## Qué hay

Dos rutas del Admin Console (SUPER_ADMIN; un lector recibe 403; no están en las listas del modo bienestar porque no son del producto):

- `GET /api/v1/admin/intelligence/explanations` — lo que `pick_explanations` (IA-254) guardó: totales (cuántas, cuántas reconstruibles, por veredicto) y las filas más nuevas con su partido, mercado, cuota, resultado, veredicto y conflictos. Filtros: `verdict`, `rebuildable`, `cursor`, `limit` (50 por defecto, 200 como máximo). Mientras no se guarde ninguna dice «sin dato» y la causa (`aun_no_se_guarda_ninguna`); si la tabla no existe todavía, `available: false`.
- `GET /api/v1/admin/intelligence/explanations/{pick_id}` — la fila de un pick **tal como se escribió antes del partido**: la explicación en seis partes (`seleccion`, `fundamento`, `en_contra`, `cuota`, `limites`, `auditoria`; `verdict`; `conflicts`), la crónica estadística básica en es y en en (once secciones, cada línea con su cita) y `kept_before_kickoff`. 404 si no se guardó ninguna.

No se recalcula nada al leer: lo que sale es lo que se escribió. No escribe nada, no llama a ningún modelo y no tiene interruptor. Mientras `FBI_PICK_EXPLANATIONS` esté apagado, las dos rutas dicen «sin dato».

## Qué NO es

No es la explicación que ve un lector: `GET /picks/{id}/explanation` (la de las cinco capas) no cambia. Que esa ruta lea lo guardado es un paso posterior, con compuerta de publicación y palabra del dueño.

## Datos de ejemplo para el lienzo

`backend/docs/owner/ejemplos_explicaciones/`: `explicable.json`, `en_conflicto.json` y `sin_respaldo.json`. Cada uno está marcado `synthetic: true` con su etiqueta bilingüe, y se **construye con el código real** de la explicación y de la crónica a partir de entradas inventadas; una prueba falla si el JSON se desvía del código (se regenera con `FBI_UPDATE_EXAMPLES=1`). La dirección de cada razón ya viene en el código de la afirmación (`hecho_a_favor` en `fundamento`, `hecho_en_contra` en `en_contra`): la web no la deduce.

## Sobre el hallazgo de UX (2-dic): un dato contrario presentado a favor

En la explicación de seis partes, lo que respalda una selección sale solo de las estadísticas que **favorecen** la selección (`relation = favour` del plan) y lo contrario va únicamente en `en_contra`; una racha de contexto no entra en `fundamento`. Una prueba nueva lo fija (`test_a_fact_that_goes_against_the_selection_never_backs_it`). El fallo que UX vio es de la explicación anterior (`GET /picks/{id}/explanation`), que sigue como estaba.

## Cómo se prueba

6 pruebas de integración con base real (lista vacía, lista con filas, filtros y cursor, detalle idéntico a lo guardado, 404 y 403, la lectura no escribe) y la prueba de los ejemplos.

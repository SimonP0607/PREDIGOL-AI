# IA-271 · El armador ofrece lo que puede armar, y «Por qué estas dos» tiene ruta

*Plan de ejecución de la segunda auditoría, requisitos C-22 y C-23 (primera parte). 4-dic-2026.*

## Armador automático (C-23)

**Qué pasaba.** El selector de competiciones contaba las selecciones combinables de toda la ventana sin aplicar los filtros que el usuario ya había puesto (mercados, cuota por selección 1,40–3,00, cuota total) y contaba selecciones en vez de partidos. Una competición con un solo partido, o con todos sus precios fuera del rango, aparecía en la lista y, al elegirla, el armador no daba nada.

**Qué cambia.** Cada opción de `competitions[]` se calcula con los filtros ya elegidos (todos menos la competición) y lleva:
- `selections` y `matches` (partidos distintos: un parlay tiene una pata por partido);
- `buildable`: si el armador puede armar con esa competición sola, comprobado con la misma regla (`fbi.parlays.builder.build`);
- `reason`: si no puede, la razón del propio armador (`no_match`, `too_few_legs`, `total_odds_cap`, `no_growth`…). Recuerda que una competición sola da como mucho dos patas (regla parlay-v4).

Las opciones que pueden armar van primero. Nada de la regla del armador cambia: solo se dice la verdad sobre lo que ofrece.

## «Por qué estas dos» (C-22)

Rutas de consola (solo SUPER_ADMIN, solo lectura) sobre lo que el trabajador guarda de cada parlay de PrediGol antes de su primer partido (IA-259, `FBI_PARLAY_EXPLANATIONS` en sombra):

- `GET /api/v1/admin/intelligence/parlays/explanations` — totales por veredicto y los más recientes (`verdict`, `cursor`, `limit`).
- `GET /api/v1/admin/intelligence/parlays/{parlay_id}/explanation` — la fila tal como se guardó: veredicto, «una de cada N», comprobaciones fallidas y sin medir, patas y la explicación de la combinación. 404 si no se guardó.

La ruta de lector es un paso posterior, con la palabra del dueño.

## Contrato para UX (aditivo)

`BuilderOption`: `matches`, `buildable`, `reason`. Rutas nuevas de consola con `read_version = parlay-explanations-read-v1`.

## Vuelta atrás

Revertir el commit. Sin migración ni interruptor.

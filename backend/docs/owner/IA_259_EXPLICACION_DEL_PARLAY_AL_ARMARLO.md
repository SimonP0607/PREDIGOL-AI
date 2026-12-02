# IA-259 · La explicación de un parlay, guardada antes de su primer partido (en sombra, apagada)

Tercer paso del encargo del 2-dic-2026 (contrato y almacenamiento de la explicación individual de un parlay). Es el equivalente, para parlays, de IA-254.

## Por qué

Lo que un parlay arriesga, cuál es su selección más débil y qué comprobaciones cumplió dependen de los precios y de las explicaciones de sus picks **tal como eran antes de los partidos**. Reconstruidas un día después, ya no son esas. Solo se conservan si se escriben cuando el parlay queda listo y no se reescriben.

## Qué hace

Un trabajo del worker, `parlay_explanations`, **apagado de nacimiento**: solo con `FBI_PARLAY_EXPLANATIONS=shadow`. Cada 15 minutos (`FBI_PARLAY_EXPLANATIONS_MINUTES`, mínimo 5) toma, como mucho 20 por pasada y los más nuevos primero, los parlays `READY` de las últimas 24 h que no tienen ningún partido empezado ni explicación guardada. Para cada uno construye `parlay-explanation-v1` (diez comprobaciones, riesgo conjunto «1 entre N», selección más débil, efecto de cada selección) y lo guarda en `ai.parlay_explanations` (migración 0190):

- una fila por parlay (`UNIQUE (parlay_id)`: la primera copia es la original y nunca se reemplaza);
- veredicto, «1 entre N», comprobaciones falladas y sin medir, número de patas;
- las patas como eran: mercado, selección, línea, cuota, probabilidad inferior, hora del partido y veredicto de la explicación de su pick;
- la explicación completa en JSON, en los dos idiomas;
- solo añadir (`ai.refuse_change()`); la tabla **rechaza una fila construida después del primer partido** (`ready_at <= built_at < first_kickoff_at`).

## Lo que NO hace

Sin modelo ni gasto: toda frase es de plantilla. No toca picks, parlays del producto, decisiones, probabilidades ni precios. Nadie lee la tabla: la ruta de la consola y el contrato de lectura son el siguiente tramo, que se hará sobre filas reales.

## Cómo se prueba / se mide

- Unidad: nace apagado, solo `shadow` lo enciende, registrado en planificador, vigilante, mapa de etapas y `flowStages.ts`, sin modelo ni UPDATE/DELETE, migración leída con un grabador.
- Con base real: apagado no guarda nada; un parlay listo se guarda una vez, antes de su primer partido, con sus patas; una segunda pasada no lo vuelve a guardar y la fila no se puede cambiar; un parlay con un partido ya empezado no se toma; la tabla rechaza una fila tardía.
- Medición cuando se encienda (de uno en uno, con el kit): a las 24 h, cuántos parlays nuevos tienen fila, el veredicto de cada uno, cuántas comprobaciones quedaron sin medir y cuánto tarda cada pasada.

## Vuelta atrás

Poner la palabra en `off` detiene el trabajo; revertir el PR quita el código y la migración solo crea una tabla vacía (su `downgrade` la quita).

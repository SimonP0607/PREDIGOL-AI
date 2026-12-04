# IA-270 · Una distancia enorme con el mercado no es valor (guardia de plausibilidad)

*Plan de ejecución de la segunda auditoría, requisito C-19 (primera parte). 4-dic-2026.*

## Qué pasaba (producción, 30 días, 170.221 selecciones liquidadas como ganadas o perdidas)

| Modelo menos mercado | Selecciones | El modelo decía | El mercado decía | Acertaron |
| --- | ---: | ---: | ---: | ---: |
| < 5 pp | 22.610 | 36,1 % | 32,2 % | 32,5 % |
| 5–10 pp | 71.703 | 46,8 % | 39,5 % | 40,3 % |
| 10–20 pp | 57.917 | 54,8 % | 41,0 % | 39,5 % |
| ≥ 20 pp | 17.991 | 67,8 % | 39,8 % | 37,6 % |

Lo ocurrido sigue al mercado, no al modelo; cuanto más se separa el modelo, peor. En la vista del dueño salía «Más de 4,25 goles: PrediGol 54 %, mercado 17 %, VE +131 %» como pick en evaluación. (Hay sesgo de selección: los picks se eligen justo donde el modelo ve más que el mercado; por eso esa distancia no puede ser el argumento.)

## Qué cambia (`fbi.picks.plausibility`)

- `judge(p_modelo, p_mercado)`: `anomalia_datos` cuando la distancia es de 20 puntos o más, en cualquier sentido; `ok` si no.
- Interruptor `FBI_PICK_DISPLAY_PROB` (apagado de nacimiento):
  - `shadow`: cada tarjeta de la vista del dueño lleva `plausibility` (`ok` / `anomalia_datos`). No cambia qué se elige.
  - `on`: la puerta de valor rechaza esa selección (`implausible_gap`): no es valor, no entra en los picks del día, ni en un parlay, ni en el armador, ni en el laboratorio.
- El umbral no se ajusta para que algo pase: es donde el registro muestra que la cifra del modelo no vale nada (lo acertado queda por debajo del mercado), y solo quita selecciones.

## Lo que no cambia

Ninguna probabilidad, modelo ni registro pasado. Con `off` todo es idéntico (prueba: una selección plausible se juzga exactamente igual con y sin la guardia).

## Siguiente parte de C-19

La cifra mostrada anclada al mercado con el peso que el registro justifique por familia (`display-prob-v1`) y el informe de calibración por franja, mercado y línea.

## Vuelta atrás

`FBI_PICK_DISPLAY_PROB=off` con el kit.

# IA-392 · Alarma diaria de la cobertura de la crónica y de su coste

**Estado (15-dic): probado en local y repetido sobre los 14 días cerrados de diciembre. Sin interruptor ni migración. Plan maestro, frente 10, punto 10.2: «cobertura y coste en el informe diario, con alarma».**

## Qué pasaba

- La cobertura de cada día (cuántos partidos tuvieron crónica aceptada antes del pitido, por qué faltó en los demás y cuánto costó; IA-341) solo la leía yo desde la conversación.
- Nada avisaba cuando un día se quedaba corto. El 5-dic, 143 de 287 partidos tuvieron crónica porque se agotó el techo diario de los lectores, y se vio horas después.

## Qué hace ahora

- El worker tiene un trabajo diario, `coverage_check`, a las 11:40 UTC (06:40 en Bogotá), cuando el día de Bogotá anterior ya terminó.
- Lee la cobertura de ese día con el mismo código de la consola (`chronicle_coverage`) y la juzga (`fbi.ops.coverage_alarm`). Hay tres alarmas:
  - **cobertura baja:** menos del 95 % de los partidos con crónica antes del pitido;
  - **nunca intentados:** algún partido con datos para contarlo que el trabajo no llegó a intentar (el plan pide cero);
  - **coste alto:** el coste por partido con crónica, más del doble de la mediana de los días anteriores.
- Cada alarma es una línea de error de su ejecución en el libro de ejecuciones: la ejecución queda `partial` y dice cuál, igual que `stall_check` con las etapas del aprendizaje. La línea de información lleva la cobertura del día en una frase.
- Solo lee. No decide ni cambia nada, y no llama a ningún modelo.

## Repetido sobre diciembre (cifras del código desplegado, 15-dic)

| Día | Con crónica | Nunca intentados | Coste por partido | Alarmas |
| --- | --- | --- | --- | --- |
| 1-dic | 41 de 90 | 2 | US$ 0,0098 | cobertura baja, nunca intentados |
| 5-dic | 143 de 287 | 132 | US$ 0,0080 | cobertura baja, nunca intentados |
| 6-dic | 147 de 172 | 8 | US$ 0,0055 | cobertura baja, nunca intentados |
| 10-dic | 55 de 59 | 1 | US$ 0,0105 | cobertura baja, nunca intentados |
| 11-dic | 71 de 71 | 0 | US$ 0,0056 | ninguna |
| 12-dic | 268 de 282 | 0 | US$ 0,0050 | ninguna |
| 13-dic | 150 de 152 | 0 | US$ 0,0061 | ninguna |
| 14-dic | 38 de 38 | 0 | US$ 0,0078 | ninguna |

- Del 1 al 10-dic la alarma habría saltado todos los días: son los días de los partidos sin pasada de Intelligence, el techo de los lectores agotado y los rechazos que corrigieron IA-307 a IA-341.
- Del 11 al 14-dic no habría saltado ninguna. La alarma de coste no habría saltado ningún día.

## Qué no cambia

- Ninguna crónica, ningún presupuesto ni ningún interruptor.
- La consola de la IA de lectores sigue enseñando la cobertura como hasta ahora (`user_ai.coverage`).

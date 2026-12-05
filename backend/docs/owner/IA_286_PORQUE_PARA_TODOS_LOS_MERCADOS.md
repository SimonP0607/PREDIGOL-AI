# IA-286 · El porqué de los picks cubre hándicap, doble oportunidad y todas las líneas de goles (C-01, C-18)

*Segunda auditoría, 5-dic-2026. `pick-explanation-v2`. Sin interruptor nuevo: sigue `FBI_PICK_WHY`.*

## La causa real del «sin porqué»

La evaluación del 5-dic midió que el 76 % de las explicaciones no tenía ningún hecho futbolístico a favor. Se investigó por mercado (explicaciones de 2 días, producción, solo lectura):

| Mercado | Sin respaldo | Causa |
| --- | --- | --- |
| Hándicap asiático | 918 de 918 | La tabla que relaciona una tendencia con la selección (`plan_v2.RELATION`) no tenía fila para AH |
| Doble oportunidad | 68 de 68 | Igual: sin fila para DC |
| Goles en líneas 1,25, 1,75, 2,0, 2,25, 2,75, 3,0… | casi todas | Solo se aceptaba la tendencia de la MISMA línea (1,5 / 2,5 / 3,5) |
| Documentos posteriores a la decisión | 56 | Dato que llegó tarde (se mantiene: nada posterior a la decisión entra) |

No era falta de hechos: era una tabla incompleta.

## El cambio

- **Doble oportunidad**: 1X y X2 — que el lado elegido gane o empate más que su liga, o que el rival pierda más, está a favor; 12 — que alguien gane.
- **Hándicap asiático** (la línea es la del lado elegido): ganar más está a favor, perder más en contra; empatar más está en contra de un hándicap que se da (línea negativa) y a favor de uno que se recibe (positiva); con línea 0, el empate no dice nada.
- **Líneas de goles no contadas**: se argumentan con la línea contada más cercana a menos de 0,5 (empate: para «más de», la de arriba; para «menos de», la de abajo). La frase sigue diciendo su propia línea («vio más de 2,5 goles…»). A más de 0,5 (4,25, 5,5…), nada.
- Los umbrales de peso estadístico **no cambian**: ningún hecho débil pasa a ser argumento.
- La revisión de defectos (`why-sample`) entiende ahora que empatar más favorece la doble oportunidad y el hándicap que se recibe.
- Un recuento de cero se dice como lo dice un lector: «no empató ninguno de sus 9 partidos».
- `pick-explanation-v2`: el trabajo vuelve a explicar, con un pick más nuevo, la selección que solo tenía explicación de la versión anterior (nada guardado se reescribe).

## Comparación de impacto (antes de activar nada)

Mismas 600 explicaciones recientes, mismos datos a la hora de cada decisión, reglas nuevas (solo lectura, 5-dic):

| Veredicto | Antes | Después |
| --- | --- | --- |
| Explicable | 27 (4,5 %) | 26 (4,3 %) |
| En conflicto (hecho a favor y algo en contra) | 99 (16,5 %) | 363 (60,5 %) |
| Sin respaldo | 474 (79,0 %) | 211 (35,2 %) |

- 262 selecciones pasan de «sin respaldo» a tener un hecho a favor con su contrapeso; 4 a explicables.
- Defectos en las 389 con porqué: **0 códigos, 0 sin sujeto, 0 sentido invertido, 0 repetidos**.
- Lo que sigue «sin respaldo» lo está de verdad (ninguna tendencia se separa de su liga a favor), y con la regla C-18 (`FBI_PICK_WHY=on`) no se mostraría.

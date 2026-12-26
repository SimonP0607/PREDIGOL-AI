# IA-573 · Lo que dicen las casas, con el mismo método en toda la página

**Estado (26-dic-2026): desplegado (#1151). Sin migración y sin interruptor: cambió cifras que ya se enseñaban.**

Sexto eje del dueño. Su decisión del 26-dic-2026: «Si, si ves que va funcionar este cambio».

## Qué cambia

La cuota de una casa lleva dentro su margen. Para saber qué probabilidad da de verdad hay que quitárselo, y PrediGol lo hacía de dos maneras: en Cuotas, en la ficha de un partido y en los calibradores con el método de Shin; en Mercados, Mi parlay, la cuota que escribe el lector y la crónica, repartiéndolo en partes iguales. Ahora es Shin en todas.

Una casa carga más margen en lo que casi nunca pasa. Repartirlo por igual da de más a lo improbable y de menos a lo probable.

## Por qué funciona

Medido en producción con los cierres de 6.814 partidos ya jugados (60 días; 178.571 selecciones con tres casas o más: resultado, goles, ambos marcan y goles de cada equipo):

| Lo que decía el método de antes | Selecciones | Antes | Ahora | Ocurrió |
|---|---|---|---|---|
| Menos de 5 % | 809 | 4,3 % | 2,8 % | 1,1 % |
| 5 a 10 % | 11.696 | 7,9 % | 5,5 % | 4,5 % |
| 10 a 25 % | 34.720 | 17,4 % | 15,0 % | 15,0 % |
| 25 a 50 % | 47.849 | 37,0 % | 36,2 % | 36,1 % |
| 50 a 75 % | 41.546 | 62,2 % | 63,2 % | 63,4 % |
| 75 % o más | 41.951 | 85,7 % | 88,2 % | 88,4 % |

Queda más cerca en todos los tramos. El error total baja de 0,49575 a 0,49338.

## Qué nota el lector

- La cifra de las casas de algo muy improbable baja 2 o 3 puntos y la de algo muy probable sube otros tantos. En lo parejo no se nota.
- La cuota justa se mueve un 5 % o más en 1 de cada 4 selecciones.
- En Mi parlay, «precio atípico» deja de saltar en cuotas altas que eran normales: de 468 marcas a 66 en los partidos de 48 horas. Ejemplo: «menos de 0,5 goles» a 34,00 salía como un 55 % por encima de su precio justo; está un 3 % por encima.
- La doble oportunidad no cambia: sus tres opciones se solapan y no son un mercado de una sola salida.

Una casa cuyos precios no llevan margen, o llevan más de un 25 % en un mercado de dos opciones, no cuenta: es un precio viejo o un error.

Ningún pick, calibrador ni pronóstico cambia: ya leían este método.

## Dónde está

`fbi.market.in_force.implied`, la única función que lo calcula para Mercados (`market_probs`), Mi parlay (`userdata.records`, `coverage.resolve`), la cuota del lector (`reader_odds`), la crónica (`chronicle.plan_v2_inputs`) y la ficha (`market_sheet`). Contrato C-14 1.5.0: `implied.method` dice `shin_media_casas`, o `proporcional_media_casas` en la doble oportunidad. La hoja de cien casos de `IA_236_COMPARADOR_CUOTA_LECTOR.md` está rehecha con el método nuevo.

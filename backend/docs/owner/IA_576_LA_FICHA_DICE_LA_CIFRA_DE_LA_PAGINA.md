# IA-576 · La ficha del partido dice la misma cifra que la página

**Estado (26-dic-2026): construido y probado. Sin interruptor y sin migración: la ficha es solo del dueño y nadie más la lee.**

Sexto eje del dueño, puntos 9.3 y 9.4: cifra propia, incertidumbre, estado de calibración, riesgos y las seis clases, en todas las líneas.

## Qué cambia

Hasta hoy la ficha (IA-559) decía de casi todas las líneas el número propio de cada modelo, sin sello y sin error medido. Desde IA-571 la página del partido enseña, en cada línea que pasó su prueba, una cifra mejor: la calibrada, con el nivel de la semana y el de su liga. Eran dos números para la misma apuesta.

Ahora hay uno:

| Línea | Qué dice la ficha |
|---|---|
| Las que la página enseña como pronóstico (resultado, más de 2,5, ambos marcan) | Esa misma cifra, con el error de su campeón |
| Las que pasaron su prueba (IA-571) | La misma cifra que ve el lector, con el error medido de esa línea |
| Las firmadas por el dueño (IA-364, IA-375) | Desde IA-579, la cifra medida, como las demás. Su número de siempre, con el error de su firma, solo donde nada medido la dice |
| Las demás | El número propio del modelo, sin sello, como antes |

Con el error medido, cada línea calibrada tiene su **cuota mínima**: la más baja a la que habría valor, contando con que la cifra se equivoque lo que se ha equivocado. Una línea sin error no la tenía.

## Medido en producción

27-dic-2026, 40 partidos de las 48 horas siguientes, con el código ya desplegado:

| Qué | Resultado |
|---|---|
| Cifras que la página dice | 11.867: las 11.867 son iguales en la ficha |
| Filas calibradas | De 5.022 a 26.465 |
| Filas con precio y cuota mínima | De 3.323 a 12.284, de 18.715 con precio |
| Tiempo de una ficha | 1,2 segundos |

## Para qué sirve en el eje 7

La selección de picks partirá de todas las líneas de un partido y no de tres mercados. La ficha es esa lista: qué línea tiene precio, cuál está calibrada, cuánto puede fallar, desde qué cuota vale la pena investigarla y por qué no se puede recomendar. Ningún pick la lee todavía.

## Lo que no cambia

- Ningún lector ve la ficha. Los picks, Mi parlay y la crónica no la leen.
- La ficha no espera al interruptor del lector (`FBI_READER_LINES`): el dueño ve la cifra antes.
- Una línea que no pasó la prueba sigue sin sello.

## Dónde está

- `src/fbi/api/services/market_sheet.py` (`_told`): la cifra de la página puesta en la ficha.
- `src/fbi/market/reader_lines.py` (`error_of`, `Gate.error`): el error de cada línea, el mayor de sus distancias medidas.
- `tests/integration/test_sheet_one_figure_ia576.py`: que la ficha y la página digan lo mismo, cuota por cuota.

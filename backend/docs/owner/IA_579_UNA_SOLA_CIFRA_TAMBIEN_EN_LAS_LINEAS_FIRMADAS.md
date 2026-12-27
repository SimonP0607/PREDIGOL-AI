# IA-579 · Una sola cifra, también en las líneas firmadas

**Estado (26-dic-2026): en curso. Sin interruptor propio: actúa con `FBI_READER_LINES` (IA-571), que está apagado. Sin migración.**

Sexto eje del dueño: «quiero que cada cuota tenga su probabilidad […] siempre y cuando pues pase por todos los análisis y todas las correcciones que se han hecho por este eje» (26-dic-2026).

## Qué se encontró

El 17-dic el dueño firmó 25 líneas de córners, tarjetas, amarillas y «mitad con más goles», y el lector las ve desde entonces en el pronóstico del partido. Salen de `family-v1` con un ajuste hecho una vez, o sin ninguno. Son de antes del sexto eje, y se dejaron fuera de sus correcciones: el nivel de la semana (IA-564) y el de cada liga (IA-575).

Se comparó cada una con la cifra que «Mercados» dice de esa misma línea, en los mismos partidos del último año (18.774 de córners, 18.590 de tarjetas y amarillas):

| Línea firmada | Se dice de más (+) o de menos (−) | Con las correcciones | Mejora por partido (milésimas) | Ligas donde falla, antes y ahora |
|---|---|---|---|---|
| Más de 2,5 amarillas del local | +3,1 puntos | 0,0 | 2,9 (error 0,6) | 4 → 0 |
| Más de 2,5 amarillas del visitante | −2,7 | 0,0 | 1,9 (0,6) | 6 → 0 |
| Más de 2,5 amarillas | +2,4 | −0,3 | 1,8 (0,7) | 11 → 0 |
| Más de 12,5 córners | −0,4 (−2,0 en los últimos 60 días) | 0,0 | 1,1 (0,4) | 0 → 1 |
| Más de 9,5 córners | +1,6 | 0,0 | 1,0 (0,4) | 3 → 1 |
| Tarjetas, siete líneas | De −0,1 a +0,6 | De 0,0 a +0,5 | De 0,2 a 1,0 (0,4 a 0,5) | De 1–5 a 0–2 |
| Amarillas, más de 1,5 de cada equipo | +1,3 y +0,1 | 0,0 | 0,9 y 0,4 (0,5 y 0,4) | 1 y 3 → 0 y 1 |
| Córners de cada equipo, ocho líneas | De −0,7 a +0,5 | De −0,7 a 0,0 | Entre −0,2 y +0,1 (0,1 a 0,3): igual | 0–1 → 0–2 |

Ninguna línea firmada se dice mejor que la corregida; cinco se dicen peor sin duda. Y dos cifras vecinas de la misma escalera salían de dos sitios distintos: la firmada mandaba y las de al lado tenían que ceder.

Las líneas firmadas jugaban con ventaja: su ajuste se hizo con partidos que están en esta misma comparación.

## Qué cambia

Con `FBI_READER_LINES` encendido:

- Las 25 líneas llevan la cifra corregida, en «Mercados» y en el bloque de córners y tarjetas del pronóstico. Es la misma en los dos sitios.
- Si una cuenta no coincide con la realidad en una liga (IA-575, «Dónde no se dice»), tampoco sale en ese bloque.
- Una línea firmada que no tiene cifra medida en ese partido conserva la suya.
- La ficha del dueño (IA-576) dice lo mismo.

Con `FBI_READER_LINES` apagado, todo sigue como hoy.

La lista de líneas de ese bloque no cambia: son las que el dueño firmó. Cambia el número que se dice de ellas.

## Dónde está

- `src/fbi/api/services/forecast.py` (`as_measured`), `src/fbi/api/services/reader_lines.py` (`ReaderLines._measured`).
- Pruebas: `tests/unit/test_reader_lines_ia571.py`, `tests/integration/test_reader_lines_ia571.py`.

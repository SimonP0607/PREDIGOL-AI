# IA-619 · Quién gana, sin cuota, solo en los partidos de liga

*Intelligence, 28-dic-2026. Un ajuste a la corrección por liga (IA-617) antes de encenderla.*

## Qué cambia para quien lee

Cuando ninguna casa tiene cuota de un partido, PrediGol dice quién gana **solo si es un partido de liga**. En una copa, un torneo continental o un amistoso sale más de 2,5 goles y ambos marcan, y quién gana no.

Con cuota de casas no cambia nada: ahí la cifra parte de lo que dicen las casas.

## Por qué

La cifra acierta en el conjunto y se aparta justo en lo que cualquiera sabe de una copa. Un año de partidos, dicho cada lunes con lo que se sabía ese día:

| Partidos | Cuántos | Se decía | Ocurrió |
|---|---|---|---|
| De liga: gana el favorito | 37.416 | 50,6 % | 50,3 % |
| De copa, clubes de distinta división: gana el de arriba | 443 | 52 % | 63 % |
| De copa, dos clubes de la misma liga: gana el local que pasaba de 50 % | 150 | 61 % | 40 % |

El Elo le da a todos los clubes el mismo número al empezar. Por eso no sabe cuánto vale cada liga: uno que gana mucho en tercera se parece a uno de mitad de tabla en primera.

En los goles no pasa: en 3.694 partidos que no son de liga, más de 2,5 se dijo 56,2 % y ocurrió 55,0 %; ambos marcan, 52,1 % y 50,3 %.

## Cómo está hecho

- `fbi.outcomecal.levels.LEAGUES_ONLY`: los mercados que solo se dicen en partidos de liga. `bind` deja fuera los demás; la página del partido y las listas leen de ahí, así que coinciden.
- Qué es una liga lo dice la ficha de cada competición (`config/competitions/sheets.yaml`). Una competición sin ficha no cuenta como liga.
- `scripts/ia_league_levels.py judge` juzga quién gana solo donde se dice. El protocolo `AD-B15` se sigue cumpliendo en los dos años: 1 de 140 ligas se apartan en el anterior y 4 de 144 en el último.

## Lo que se puede mejorar

Aprendiendo cuánto vale cada liga de los partidos entre clubes de ligas distintas (6.593 hasta diciembre de 2025), el Elo acierta más en los 5.751 del último año: el error baja 5,9 milésimas (margen: 1,3). Sirve para los picks de copa, que hoy salen del modelo sin esa corrección. Va con el eje 7.

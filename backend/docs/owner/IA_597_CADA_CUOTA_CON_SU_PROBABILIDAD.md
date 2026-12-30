# IA-597 · Cada cuota con su probabilidad: también las que casi nunca salen

**Estado (27-dic-2026): construido. Sin migración y sin interruptor nuevo: cambia lo que dice `FBI_READER_LINES`, que se enciende para los lectores el 28-dic.**

Sexto eje del dueño: «quiero que cada cuota tenga su probabilidad para enseñársela al lector, siempre y cuando pase por todos los análisis y todas las correcciones». Desde que Mercados enseña también el marcador exacto y otros 33 mercados, muchas cuotas salían solas. Medido el 27-dic con todos los partidos que tenían cuotas en las siguientes 60 horas, 84 partidos y 58.834 cuotas:

| Mercado | Cuotas | Con probabilidad, antes | Ahora |
|---|---|---|---|
| Marcador exacto | 15.801 | 22,8 % | 95,1 % |
| Goles y resultado del partido | 16.867 | 90,7 % | 91,0 % |
| Goles de cada mitad | 15.608 | 95,3 % | 95,6 % |
| Córners | 9.216 | 89,1 % | 96,8 % |
| Descanso y final | 756 | 0 % | 85,6 % |
| Tarjetas | 518 | 60,2 % | 60,6 % |
| Tiros | 68 | 100 % | 100 % |
| **Todas** | **58.834** | **72,0 %** | **93,9 %** |

En 79 de los 84 partidos la llevan nueve de cada diez cuotas o más. Ninguna de las 42.334 cifras que ya se daban cambió.

## «<1 %» y «>99 %»

Las casas ponen precio al 9-8 y a más de 9,5 goles. Eso ocurre una vez en decenas de miles de partidos: una línea así no se puede medir por separado, y por eso salía sin cifra. Tampoco hace falta. Al lector se le dice «<1 %», y lo que se comprueba es esa frase, con todas las cifras del mercado que caen ahí:

| Mercado | Cifras por debajo de 0,5 % | Dijimos, de media | Ocurrió |
|---|---|---|---|
| Marcador exacto del partido | 424.827 | 0,03 % | 0,04 % |
| Marcador exacto de la 1.ª mitad | 472.710 | 0,02 % | 0,01 % |
| Marcador exacto de la 2.ª mitad | 462.845 | 0,02 % | 0,02 % |
| Córners: más, exactos o menos | 277.949 | 0,19 % | 0,20 % |

Las reglas:

- Las cifras se miran en dos tramos, hasta 0,25 % y de ahí a 0,5 %. En los dos, lo ocurrido tiene que quedar por debajo del 1 % con dos errores de margen, en 3.000 partidos o más. Lo cumplen 31 mercados. En los demás, casi siempre por tener pocas cifras así, la cuota sigue saliendo sola.
- «>99 %» es lo mismo dicho del lado contrario, y se mide junto.
- No se dice al lado de una cuota que paga como si ocurriera tres veces de cada cien o más. En la muestra pasaba en 8 de 11.719: la casa sabe algo que nosotros no.
- La página ya escribía «<1 %» y «>99 %» (UX-524). La API manda 0 o 100 en `pct`, y en `value` la cifra entera.

## Descanso y final

Eran nueve apuestas y pasaban o no todas juntas. Ahora cada una pasa por sí sola, como los marcadores exactos. Salen ocho; «local al descanso y local al final» no, porque lo decimos el 27,6 % de las veces y ocurrió el 25,6 %. En los 139.209 partidos de cuatro años ese reparto sí cuadra: es lo esperable de dos meses de partidos, y se volverá a medir.

## Córners más allá de lo que se guardaba

El modelo guarda las líneas de 4,5 a 18,5 córners y las casas piden de 1 a 22. Las que faltaban se leen de la misma cuenta. Pasan las de 1,5 a 22,5 y todas las de «exactos» de 2 a 22, con 18.774 partidos.

## Lo que sigue saliendo sin probabilidad

*IA-624, el 28-dic, cierra la primera línea de esta tabla y la última, y parte de la segunda: `IA_624_UNA_SOLA_CUENTA_DE_GOLES.md`.*

| Qué | Por qué | Cuándo |
|---|---|---|
| Más o menos de 1 gol de un equipo | Pasan la medida, pero les faltan entre 68 y 90 partidos para los 3.000 | Al volver a medir, el 30-dic |
| Local-local, empate con dos goles o más, 1 gol exacto del local, sus goles par o impar y su línea de 1 en la 2.ª mitad | Lo dicho y lo ocurrido se separan entre 1,6 y 2,3 puntos | Se vuelve a medir con más partidos |
| Quién ve más tarjetas y su hándicap | Los empates ocurren 1,51 puntos más de lo que decimos, y el límite es 1,5 | Igual |
| Tarjetas y córners en algunas ligas | Allí lo dicho y lo ocurrido no coinciden (IA-575) | Cada nueva medición |
| Los goles de 3 de los 84 partidos | «Ambos marcan», sin precio todavía, no cabe con los goles y el resultado, que sí lo llevan | Horas antes del partido, cuando las casas lo cotizan |

## Vigilar y volver a medir

El marcador semanal (`python -m scripts.ia_reader_lines_score --days 7`) cuenta aparte lo dicho como «<1 %»: cuántas cifras y cuántas ocurrieron. Se vuelve a medir como dice `IA_571_LA_PROBABILIDAD_AL_LADO_DE_CADA_CUOTA.md`; los extremos salen en el mismo archivo, en `ends`.

## Dónde está

- `src/fbi/market/reader_lines.py`: `ends_hold` (la comprobación) y `beside` (la cuota de al lado).
- `src/fbi/market/reader_lines.json`: 1.000 líneas medidas, 953 pasan; los goles, con los partidos hasta el 27-dic.
- `src/fbi/api/services/reader_lines.py`: `told`, lo que se le dice al lector de cada cuota. La ficha del dueño lee lo mismo (IA-576).
- `scripts/ia_reader_lines.py`: `AtTheEnds`, la medición.

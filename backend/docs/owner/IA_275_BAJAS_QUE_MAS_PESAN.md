# IA-275 · Las bajas que más pesan, marcadas por el servidor

*Plan de ejecución de la segunda auditoría, requisito C-13 (primera parte). 4-dic-2026. Aditivo; sin interruptor.*

## Qué pasaba

La pestaña Bajas (UX-285) decidía en el navegador qué ausencias mostrar primero (portero titular, máximo goleador de los ausentes, titular habitual), con la temporada que ya trae cada baja. Con esa regla en el navegador, la crónica y los picks no podían decir lo mismo.

## Qué cambia

`fbi.api.services.absence_importance` (`absence-importance-v2`) es la regla, en un solo sitio. Cada `Absence` de la ficha del partido lleva `importance`, en este orden:

- `keeper`: portero que es titular habitual;
- `scorer`: el ausente con más goles de su lado, desde tres (IA-589; un empate lo da a cada uno);
- `starter`: titular habitual, con al menos la mitad de los partidos terminados del equipo en la competición como titular.

Sin temporada, no hay marca: nunca se adivina.

## Qué temporada lee (UX-408, 23-dic-2026)

La que dice la línea de esa baja en la pestaña: contada de los partidos de su club en la competición (UX-384), que no se deja los que el proveedor no reparte por jugador. Es la misma en la pestaña, en la lectura, en la crónica y en los picks (`center._weighed`). La regla de arriba no cambia.

Donde menos del 80 % de los partidos del club dicen quién jugó, la marca es la de antes: lee el total del proveedor, entero.

Medido en producción el 23-dic-2026, en los 367 partidos de los siete días siguientes: de 125 bajas cambian 3 (dos jugadores de la League One que pasan a «titular habitual»); ninguna pierde su marca.

## Desde tres goles (IA-589, 27-dic-2026)

UX vio «Su goleador» en jugadores con un solo gol. Medido en producción el 27-dic-2026, en los 165 partidos de los tres días siguientes con análisis: 17 de las 27 marcas de goleador eran de jugadores con uno o dos goles. Ahora hacen falta tres, los mismos que ya pedía la web. En 7 de esos partidos una baja deja de pesar: solo tenía esa marca.

## Para UX

El campo es aditivo. UX puede leer `importance` en vez de calcularlo. Una lista vacía significa «sin marca».

## Lo que falta

Nada: la crónica y los picks leen la misma marca desde IA-282.

## Vuelta atrás

Revertir el commit.

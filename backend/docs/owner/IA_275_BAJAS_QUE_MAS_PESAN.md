# IA-275 · Las bajas que más pesan, marcadas por el servidor

*Plan de ejecución de la segunda auditoría, requisito C-13 (primera parte). 4-dic-2026. Aditivo; sin interruptor.*

## Qué pasaba

La pestaña Bajas (UX-285) decidía en el navegador qué ausencias mostrar primero (portero titular, máximo goleador de los ausentes, titular habitual), con la temporada que ya trae cada baja. Con esa regla en el navegador, la crónica y los picks no podían decir lo mismo.

## Qué cambia

`fbi.api.services.absence_importance` (`absence-importance-v1`) es la regla, en un solo sitio. Cada `Absence` de la ficha del partido lleva `importance`, en este orden:

- `keeper`: portero que es titular habitual;
- `scorer`: el ausente con más goles de su lado (si son más de cero; un empate lo da a cada uno);
- `starter`: titular habitual, con al menos la mitad de los partidos terminados del equipo en la competición como titular.

Sin la temporada del proveedor, no hay marca: nunca se adivina.

## Para UX

El campo es aditivo. UX puede leer `importance` en vez de calcularlo. Una lista vacía significa «sin marca».

## Lo que falta

Alinear la marca de la crónica y de los picks, que hoy usan `key` del paquete (otra regla, `fbi.ai.context.importance`). Es la segunda parte.

## Vuelta atrás

Revertir el commit.

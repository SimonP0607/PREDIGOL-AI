# IA-634 · Los lectores de Intelligence leen los lados de un partido ya corregidos

Pedido por PM el 28-dic-2026. El proveedor a veces da a cada equipo los jugadores del otro: en las alineaciones, en las estadísticas de jugadores, en los goles, las tarjetas, los cambios o las revisiones de video. Desde BE-136 (`sides-v2`, 24-dic) el sistema guarda qué listas de qué partidos vinieron al revés, y cuatro vistas dan esas listas con el lado bien. El dueño lo pidió el 18-dic: «la idea es tomar todo para que no suceda este tipo de errores».

Las páginas del lector ya leían esas vistas. Los lectores de Intelligence —lo que arma la crónica, las revisiones, las noticias, los jugadores— todavía leían las tablas tal como llegan.

## La regla, para cada lector

| El lector pregunta | Qué lee |
|---|---|
| **Qué es verdad** (una página, una revisión de un partido ya jugado) | La vista, con el lado bien |
| **Qué se sabía en un momento** (un paquete o un informe armado «a las 3 de la tarde») | La tabla, con el lado girado solo por las correcciones que ya podían saberse a esa hora. Una corrección se descubre en los partidos que esos jugadores jugaron después: aplicarla antes sería leer el futuro |
| **Algo en que el lado no importa** (si una lista existe, cuándo llegó, cuántas filas tiene) | La tabla, como hasta ahora |

Para el segundo caso hay una pieza nueva, `fbi/core/sided.py`: da la misma forma que la vista, a la hora que se le pida.

## Primera etapa (este cambio)

| Lector | Qué lee ahora |
|---|---|
| La revisión de una crónica después del partido: quién jugó y cuántos minutos | Las vistas |
| La revisión de un partido: su alineación y los titulares habituales del equipo en sus tres partidos anteriores | Las vistas |
| El post mortem: las tarjetas rojas y los goles, y de qué lado fueron | La vista |

En los 436 partidos corregidos, estas tres revisiones dicen ahora de quién fue cada jugador y cada tarjeta. En los demás no cambia nada.

## Lo que sigue, por etapas

Cada familia de lectores necesita mirarse por separado antes de cambiarla, porque algunas guardan el lado con que escribieron:

- **Los titulares de cada equipo y sus probabilidades.** Lo guardado lleva el lado que dio el proveedor antes del partido: hay que unir por jugador y tomar el lado de la vista.
- **La memoria de cada partido** (las capas que usa la crónica). Tiene su propia detección de alineaciones cruzadas y una huella por partido: al cambiar, los partidos corregidos se vuelven a armar una vez. Se mide antes cuántos son y cuánto tarda.
- **El paquete, el informe del partido y las noticias.** Leen «a una fecha»: usan la pieza nueva.

## Cómo se comprobó

- `tests/integration/test_sided_ia634.py`: la pieza nueva da las columnas de la vista; con la corrección ya conocida dice lo mismo que la vista, y antes, lo que dio el proveedor. En las trece combinaciones de listas cruzadas de la prueba de BE-136.
- Los cinco lectores cambiados entran en la prueba de BE-136 (`test_sided_readers_be136.py`): un partido que vino al revés se lee igual que si hubiera venido bien, y sin la corrección cada lector nota el error.

## Antes de fusionar

En producción y en solo lectura: comparar estas tres revisiones en una muestra de partidos, con el cambio y sin él. Deben salir iguales salvo en los partidos corregidos.

## Cómo volver atrás

Revertir el PR. No hay dato guardado que deshacer.

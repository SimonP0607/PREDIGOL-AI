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

## Primera etapa: las revisiones de un partido ya jugado

| Lector | Qué lee ahora |
|---|---|
| La revisión de una crónica después del partido: quién jugó y cuántos minutos | Las vistas |
| La revisión de un partido: su alineación y los titulares habituales del equipo en sus tres partidos anteriores | Las vistas |
| El post mortem: las tarjetas rojas y los goles, y de qué lado fueron | La vista |

En los 436 partidos corregidos, estas tres revisiones dicen ahora de quién fue cada jugador y cada tarjeta. En los demás no cambia nada.

## Segunda etapa: el informe del partido, las noticias y la memoria

| Lector | Qué decía mal de un partido que vino al revés | Qué lee ahora |
|---|---|---|
| El informe de cada equipo: goles, tarjetas y cambios de sus últimos diez partidos, la formación, los titulares, los minutos de cada jugador | Contaba los del rival; si las estadísticas delataban la hoja, dejaba los titulares fuera | Lo que se sabía a esa hora |
| El técnico de cada banco, hoy y en los enfrentamientos anteriores | El del rival | Lo que se sabía a esa hora |
| La selección que se toma como referencia cuando no hay alineación | La del rival | Lo que se sabía a esa hora |
| Los minutos de los titulares habituales y la rotación | Tenía su propio arreglo (IA-523), que se queda para el partido que nadie ha corregido todavía | Lo que se sabía a esa hora |
| La formación más usada, el banco del equipo, el catálogo de nombres de la investigación, quién fue titular y no puede estar lesionado | Los del rival | Lo que se sabía a esa hora |
| Las noticias: si un jugador es titular habitual y si un técnico sigue en su equipo | Los del rival | Lo que se sabía a esa hora |
| Los nombres con que se reconoce a cada jugador en una noticia | Ponía a 22 jugadores en el equipo contrario | La vista |
| El acierto de cada fuente: dijo que faltaba y no jugó | Buscaba al jugador en la hoja del rival y daba por buena la noticia | La vista |
| La memoria de cada partido y la de cada técnico | Marcaba la hoja como cruzada y no contaba su formación | La vista |
| Los titulares y sus probabilidades | Unía por el lado que dio el proveedor: no salía nadie | Une por jugador; el lado, el de la alineación de la página |
| El laboratorio de tiros por jugador | El lado del rival | La vista |

**La memoria de los partidos corregidos se vuelve a armar una vez**, porque su huella cambia: los de los últimos diez días en el pase de cada media hora, y los demás, hasta 400 días atrás, en el repaso de cada día. Son unos cientos y caben en lo que ya hace cada uno.

## Los que se quedan como están, y por qué

- **La alineación del propio partido antes de empezar** (el paquete, la evaluación a última hora, el aviso de la alineación en la crónica): una corrección solo existe desde que el partido empieza.
- **Los que solo preguntan si una lista existe, cuándo llegó o cuántas filas tiene**, y los que buscan a un jugador en cualquiera de las dos hojas.
- **Lo que dijo el proveedor, tal como lo dijo** (`provider_facts`): es su palabra, y se guarda como suya.
- **Los modelos de jugadores y el de quién falta** (`players/history`, `familylevel/match_job`): el dato corregido cambia lo que aprenden. Se mide antes de encenderlo, en un cambio aparte.

## Cómo se comprobó

- `tests/integration/test_sided_ia634.py`: la pieza nueva da las columnas de la vista. Y las veinte consultas que leen «a una fecha», cada una sobre un partido que vino al revés, en las trece combinaciones de listas cruzadas: después de conocerse la corrección contestan como si hubiera venido bien; antes, lo que dio el proveedor. Una guarda no deja entrar otra consulta sin su prueba.
- Las que leen la vista entran en la prueba de BE-136 (`test_sided_readers_be136.py`): un partido que vino al revés se lee igual que si hubiera venido bien, y sin la corrección cada lector nota el error.
- `tests/integration/test_match_knowledge_reader.py`: un partido corregido deja de estar marcado, dice sus dos formaciones y se vuelve a armar una sola vez; ninguno más cambia.

## Antes de fusionar

En producción y en solo lectura: las 37 consultas, antes y después, sobre los partidos de los próximos tres días y los corregidos de los últimos cinco meses. Tienen que contestar igual, salvo donde hay una corrección, y tardar parecido.

## Cómo volver atrás

Revertir el PR. No hay dato guardado que deshacer.

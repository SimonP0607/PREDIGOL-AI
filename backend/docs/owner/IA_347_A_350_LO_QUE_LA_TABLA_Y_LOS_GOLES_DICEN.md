# IA-347 a IA-350 · «No se juega nada» solo cuando está calculado, los cuadrangulares como grupos, los goles recientes que no son «el máximo goleador» y los nombres con su apóstrofo (11-dic-2026)

Tercer lote del frente de crónicas del plan maestro integrado. No sale de un control nuevo sobre lo que escribe el modelo: sale de cuatro **datos** que se le entregaban mal, y que por eso ningún control podía corregir. Los encontré leyendo contra sus datos la primera muestra de crónica básica y el noveno laboratorio de plazas.

## Qué encontré

**1. «Su máximo goleador es…», de un jugador que no lo es.** El dato que la historia llama `top_scorer` no era el goleador del equipo. El dosier lista los seis jugadores que más pesan en los últimos diez partidos del equipo (por minutos, sobre todo); el dato tomaba **el primero de esa lista que hubiera marcado** y sus goles **de esos diez partidos**, y el glosario se lo presentaba al modelo como «the team's top scorer».

- En las crónicas mostradas de siete días (620 partidos), **938 frases** decían «su máximo goleador es…»; 498 partidos tenían al menos una.
- En **301** de ellas el propio paquete tenía a otro jugador de la lista con más goles en esos mismos partidos: «Yamal es el máximo goleador del equipo con 6 goles» (Raphinha, 11); «A. Hakimi es su máximo goleador, con 3 goles» (Mayulu 5, Doué 4); K. Ajer, central del Brentford, con 2 (Igor Thiago y Lewis-Potter, 3). En otras 174 empataba con otro.
- Y en **todas**, los goles de diez partidos se leían como los de la temporada.

**2. «No tiene nada en juego en la tabla», sin cálculo.** `settled` solo miraba las zonas **con nombre** a cada lado del equipo:

- para un equipo en descenso, la «zona de arriba» eran las plazas de ascenso o internacionales, nunca la línea de salvación;
- para el último en plaza internacional, la «zona de abajo» era el descenso, nunca el séptimo a un punto;
- el líder y el segundo comparten las palabras de su zona: un título peleado en la última jornada no dejaba «nada en juego» a ninguno de los dos.

Además se fiaba de los partidos que el proveedor tiene cargados, y a veces tiene media temporada: el 11-dic, 16 de las 30 jornadas de la Division 1 de Emiratos, 19 de 34 de la de Arabia Saudí, 17 de 26 de la Pro League de Emiratos, 22 de 33 de la Super League suiza. Y no contaba los partidos aplazados (65 en sesenta días).

En los paquetes de los partidos del 4 al 13-dic, **57 equipos** salían «sin nada en juego»: los ocho clasificados provisionales de los grupos de la Champions africana tras **una** jornada de seis, un equipo en descenso de la Bundesliga femenina con 15 partidos por jugar, el Dubai City (15.º, en diciembre). La crónica única (v4) ya excluía esta afirmación desde IA-103, que midió 4 falsas de 5; la crónica que hoy ve el lector la seguía contando, y el dato llega también a la ficha y a los agentes.

**3. Los cuadrangulares, fundidos.** El proveedor entrega los dos grupos de un cuadrangular con **el mismo nombre**, y se guardaban y leían como una sola tabla de ocho con cada puesto dos veces. Siete tablas en veinte días: Primera A y Primera B de Colombia, Venezuela (Apertura y Clausura), el Torneo Intermedio de Uruguay (dos series de ocho) y el Australian Championship (cuatro grupos de cuatro). Las distancias de un equipo se medían contra equipos del otro grupo.

**4. «N&apos;Diaye».** El proveedor manda el apóstrofo de un nombre como `&apos;`. 392 jugadores lo llevan así guardado (62 en los partidos de sesenta días): «A. N&apos;Diaye», «G. O&apos;Donkor», «E. Eto&apos;o Pineda». El nombre entraba tal cual en los datos que ve el lector y en los controles de la crónica, donde el «N'Diaye» que escribe el modelo no era el nombre de nadie.

## Qué cambia

### IA-349 · Los goles de los últimos partidos, contados como tales

- El dato pasa a ser el jugador de la lista con **más goles** en esos partidos (empatados, el primero de la lista) y lleva un parámetro nuevo, `matches`: los partidos que jugó. Solo se da con dos goles o más: con uno, un laboratorio leyó «marcó el único gol de su equipo en su partido reciente», que el dato no dice.
- El modelo lo recibe con las palabras para contarlo («4 goles en 8 partidos recientes») y con lo que **no** es: el máximo goleador del equipo ni un total de temporada.
- Una frase que llame a un jugador «máximo goleador», «goleador del equipo», «pichichi» o «top scorer» **se rechaza**, salvo que lo diga una noticia que la frase cita.
- La crónica básica y las plantillas de alineaciones de la v4 dejan de decirlo.

### IA-347 · «Nada en juego», solo si nada puede cambiar

Un equipo no tiene nada en juego cuando se cumplen las tres cosas:

1. **Hacia arriba:** no alcanza a la última fila de la zona de arriba, aunque esa fila perdiera todo. La zona de arriba es la fila más cercana con otra descripción, **también si no tiene ninguna** (la media tabla es una zona).
2. **Hacia abajo:** no pueden alcanzarle tantos equipos de abajo como filas le quedan en su zona, cada uno con los partidos que le quedan **a él** (no los del propio equipo).
3. **El primer puesto**, de cualquier tabla: si es suyo, nadie lo alcanza; si no, él no lo alcanza.

Y solo sobre **un calendario entero**: tantas jornadas, para su número de equipos, como tuvo la misma fase la temporada anterior. Si no hay temporada anterior comparable, no se sabe, y no se dice. Un partido aplazado cuenta como pendiente.

### IA-348 · El grupo propio

Una tabla con puestos repetidos se lee como el grupo **propio** del equipo: los equipos que el calendario de esa fase une entre sí. Si eso no deja una fila por cada puesto (no se conocen los partidos de la fase, o un partido une los grupos), la tabla no se lee y no se dice nada de ella.

### IA-350 · El nombre, con su apóstrofo

La lectura escribe el nombre como es («A. N'Diaye») en las bajas, las bajas importantes y los goles recientes. El nombre guardado no cambia: corregirlo en la ingesta y en lo ya guardado es trabajo de backend, y queda anotado.

## Comprobado

**«Nada en juego», sobre los 592 partidos de los cinco días siguientes** (solo lectura, mismas tablas, código desplegado frente a esta rama; 1.067 lados):

| | Desplegado | Esta rama |
|---|---|---|
| Lados «sin nada en juego» | 29 | 20 |
| Dejan de serlo | | 9 |
| Nuevos | | 0 |

Leí los 29 contra su tabla. **Los 9 que dejan de serlo eran falsos o no demostrables:** el líder y el segundo de Noruega (71 y 68 puntos, una jornada por jugar); el Delfín, a tres puntos de la salvación con un partido; el 14.º de Noruega, en plaza de promoción a un punto del 13.º; dos equipos de la Bundesliga femenina con 15 partidos por jugar; y tres de Emiratos con el calendario a medias. **Los 20 que quedan son ciertos**, uno a uno (por ejemplo, el 8.º, el 9.º y el 10.º de Noruega no pueden caer a la promoción y el 11.º sí: la regla dice exactamente eso).

**Una temporada cerrada, jornada a jornada** (Premier League 2025-26, jornadas 20 a 37, cada equipo; queda como prueba del CI): la regla nueva dice «nada en juego» **27 veces y ninguna falsa**. La anterior, sobre las mismas tablas, **49 veces y 4 falsas**: tras la jornada 34, del líder y del segundo, empatados a 73 puntos (el título cambió de manos), y dos veces del 18.º, que se salvó.

**El goleador, sobre siete días de crónicas mostradas** (solo lectura; 674 crónicas con la misma huella, 18.246 frases): el control nuevo rechaza **2.104 frases** (1.052 por idioma, de 559 crónicas). Leídas por expresión: todas llaman a un jugador goleador del equipo; ninguna otra frase nueva rechazada.

**Laboratorio** (US$ 0,36 del presupuesto de laboratorio; el sobre de lectores no se tocó). Dos pasadas de 30 partidos por jugar; cada crónica se escribió dos veces con los mismos partidos, por el código de #824 y por esta rama.

| | Código de #824 | Esta rama |
|---|---|---|
| Crónicas aceptadas | 57 de 60 | 56 de 60 |
| Llamadas al modelo | 106 | 120 |
| Frases aceptadas que llaman a un jugador «máximo goleador» | 204 | 0 |
| Frases sobre los goles de un jugador | | 194 |

- En la rama, **192 de las 194 frases dicen los goles y los partidos exactamente como el dato** («M. Żukowski marcó 6 goles en 9 partidos recientes», «Álvaro Morata has scored 4 goals in 7 recent matches»). Las otras dos eran la misma frase en los dos idiomas, de un dato de un gol en un partido («marcó el único gol de su equipo en su partido reciente»): por eso el dato ya no se da con un solo gol.
- En la primera pasada, en 19 de 56 lados el jugador es otro que el de antes (Magdeburgo: M. Żukowski, 6 goles, en lugar de E. Iyoha, 5).
- **La rama usó un 13 % más de llamadas en las dos pasadas** (61 y 59 frente a 54 y 52). Miré, intento a intento, por qué se rechazaba cada respuesta en la segunda pasada: ninguna por el goleador; los motivos son los de siempre (sede de un enfrentamiento, orden de resultados, zona de descenso, números) y se reparten igual entre los dos brazos (primer intento rechazado: 20 y 22 de 30). No he encontrado la causa de la diferencia; la sigo en producción con el indicador diario de cobertura.
- Una frase aceptada en inglés añadió un apodo inventado («Lorient-era scorer L. Ajorque…», de un jugador del Brest); en español no estaba. Ningún control compara las palabras de un idioma con las del otro: anotado.

**Pruebas.** Unitarias nuevas: «nada en juego» (10, con la temporada cerrada), el jugador del dato (1), sus palabras y el control (1), la frase de la crónica básica (1), el nombre con su apóstrofo (1). Integración nueva: el paquete con calendario entero, a medias y sin temporada anterior, el partido aplazado, los dos grupos bajo un nombre y la tabla que no se puede leer (6).

## Qué verá el lector

- Deja de leer «su máximo goleador es…». Lee, por ejemplo, «Igor Thiago lleva 3 goles en 7 partidos recientes».
- Deja de leer «no tiene nada en juego» de un equipo que sí se juega algo; lo sigue leyendo cuando es verdad.
- En un cuadrangular, las distancias son a los equipos de su grupo.

## Lo que no hace

- **No da el goleador de la temporada.** Hay dos fuentes y ninguna sirve hoy tal cual: las estadísticas de temporada del proveedor que guardamos son del 23-nov (18 días), y la ficha del jugador (C-13) cuenta la temporada de una competición, pero falta casarla con el jugador del paquete (seguimiento ya anotado en PM-11-07). Es la pieza siguiente: «máximo goleador del equipo en la liga» dicho con la cifra de la ficha, la misma que ve el lector en el perfil.
- **No dice «nada en juego» donde no hay temporada anterior comparable** (por ejemplo, la National League North y South, cuya fase cambió de nombre). Se pierde alguna afirmación cierta; ninguna falsa.
- **No arregla la tabla de ocho en la ficha del partido.** El grupo propio se usa para lo que se juega cada equipo; la tabla que se muestra sigue como la entrega el proveedor. Es trabajo de ingesta, coordinado con backend y UX.
- **No activa plazas.** `FBI_CONTEXT_PLACES` sigue en sombra: el noveno laboratorio dejó 7 de 30 crónicas con una frase de tabla falsa o sin respaldo. El siguiente lote cambia el método (la frase de tabla la escribe el código).

## Riesgo y vuelta atrás

- **Al desplegar cambia la huella de la historia de casi todos los partidos** (el dato del goleador lleva un parámetro más y a veces otro jugador). Las crónicas de los partidos por jugar se escriben de nuevo en las vueltas siguientes, con el sobre de lectores (alrededor de medio dólar, una vez). Hasta entonces el lector ve los datos sin crónica en esos partidos.
- Sin interruptores nuevos ni migración. La vuelta atrás es revertir el PR.

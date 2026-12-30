# IA-504, IA-505, IA-515, IA-517 a IA-526 · Segundo eje: qué se juega en cada partido

**Estado (23-dic-2026): los pasos 1 a 9 del orden que aprobó el dueño, desplegados y vistos en producción (el 4, el 23-dic a la 1:51 a. m. en Colombia, #1011; el 5 y el 6, a las 2:11 a. m., #1013; el 7, el 8 y el 9, a las 3:45 a. m., #1014). El paso 11, la medición (IA-522), hecho y corrido: ninguna circunstancia mejora el pronóstico. El paso 10 (mejores terceros) tiene fecha en el calendario de lecturas: antes de junio de 2027. Una corrección del paso 7 (IA-523, 23-dic): una hoja de titulares que el proveedor guarda en el lado del rival ya no cuenta como una rotación. Las dos cosas que esperaban el sí del dueño, que lo dio el 23-dic: los viajes (IA-524) y la tabla de combinaciones de tres o más partidos (IA-525). Y, pedido por UX, el código de lo que decide cada final (IA-526). Sin interruptor, sin migración y sin gasto de Claude: todo lo escribe el código.**

El dueño pidió el 22-dic que la crónica explique con precisión qué se juega cada partido, y que solo publique lo que esté comprobado: «Quiero que Intelligence haga las matemáticas internamente y después traduzca esas conclusiones a lenguaje futbolístico comprensible». Esta guía se amplía con cada paso del eje.

## Qué dice ya la crónica

Las frases de abajo las escribe el código, no el modelo: el modelo no recibe esos hechos y no puede cambiarlos. Las que son del partido van al final de la entradilla; las que son de un solo equipo (pasos 7 a 9 y, desde IA-521, la carga, la racha y el próximo partido del paso 6), al final del párrafo de ese equipo.

| Paso | Qué dice | Ejemplo |
|---|---|---|
| 1 (IA-504) | El nombre de la ronda y lo que decide, según el reglamento | «La eliminatoria decide una plaza en la Serie A la próxima temporada.» |
| 2 (IA-505) | En una copa: qué pasa si empatan, qué da ganar y la división de cada equipo | «El partido decide quién juega los cuartos de final; si termina empatado, habrá prórroga y, si hace falta, penaltis.» |
| 3 (IA-515) | Los partidos jugados junto a cada distancia | «Walsall es 7.º, en puestos de playoff de ascenso, a 4 puntos de los puestos de ascenso directo con un partido menos.» |
| 3 (IA-515) | Dos equipos que no han jugado los mismos partidos | «Billericay Town tiene 1 punto menos que Maidstone Utd y ha jugado un partido menos.» |
| 3 (IA-515) | Los partidos que quedan, en la recta final de una fase | «A los dos equipos les quedan 4 partidos en la liga, contando este.» |
| 4 (IA-517) | Lo que ya está decidido | «Al-Khor ya está eliminado.» |
| 4 (IA-517) | Lo que le da cada resultado, pase lo que pase en los demás partidos | «Si gana, Al-Rayyan SC se clasifica para los cuartos de final, pase lo que pase en los demás partidos.» · «A Lusail City le basta un empate para…» |
| 4 (IA-517) | Lo que pierde con cada resultado | «Si pierde, Qatar SC queda eliminado.» · «Al-Gharafa necesita ganar: con un empate o una derrota queda eliminado.» |
| 4 (IA-517) | Si depende de otros | «Aun ganando, Al-Gharafa necesita otros resultados para clasificarse para los cuartos de final.» |
| 4 (IA-518) | El otro partido que decide con el suyo, en su último partido de la tabla | «Bucaramanga necesita ganar y que Junior no gane a Tolima para clasificarse para la final.» |
| 4 (IA-518) | Un resultado que lo dejaría igualado a puntos | «…; si Junior gana a Tolima, terminaría igualado a puntos y decidirían los criterios de desempate.» |
| 4 (IA-518) | El puesto en una tabla que el proveedor no da | «Lusail City es 1.º en la tabla.» · «X es 2.º en su grupo.» |
| 4 (IA-518) | El último partido de los dos, donde lo dice el reglamento | «Es el último partido de los dos equipos en esta fase del torneo.» · «…en su grupo.» |
| 4 (IA-518) | Una liga que se parte en dos grupos | «Si gana, X se clasifica para el grupo por el título, pase lo que pase en los demás partidos.» |
| 5 (IA-519) | Dos equipos fuera de toda zona y a 3 puntos o menos de la misma línea | «St Mirren y Dundee son rivales directos por la permanencia: los separa 1 punto.» |
| 5 (IA-519) | Dos equipos en la misma zona | «Los dos equipos están en zona de descenso: los separa 1 punto.» |
| 5 (IA-519) | Dos equipos en dos tipos de plaza de la misma zona | «X, en puestos de ascenso directo, tiene 1 punto más que Y, que está en puestos de playoff de ascenso.» |
| 6 (IA-520) | El descanso de los dos, cuando uno llega con 4 días o menos y hay diferencia | «Blackpool llega con 4 días de descanso y Huddersfield, con 7.» |
| 6 (IA-520) | La carga de partidos | «Es el tercer partido de Blackpool en una semana.» |
| 6 (IA-520) | Una racha de partidos como local o como visitante | «Es el tercer partido seguido de Folkestone Invicta como local y de Dover como visitante.» |
| 6 (IA-520) | El próximo partido, si es de otra competición y a 4 días o menos | «X vuelve a jugar 3 días después, como visitante ante Y (UEFA Champions League).» |
| 6 (IA-524) | A cuánto está de su estadio, desde 1.000 km | «Perth Glory juega a unos 3.600 km de su estadio, en línea recta.» · «Palmeiras juega en campo neutral, a unos 11.900 km de su estadio en línea recta.» |
| 6 (IA-524) | El partido anterior, si fue así de lejos y hace 4 días o menos | «Getafe jugó 3 días antes a unos 1.500 km de su estadio, en línea recta (UEFA Europa Conference League).» |
| 7 (IA-521) | Lo que hicieron sus alineaciones con poco descanso, sin decir que rotará | «Leyton Orient juega con 4 días de descanso: en los últimos seis meses, las 15 veces que tuvo 4 días o menos repitió de media 4,8 de los 11 titulares del partido anterior; con más descanso, 8,0.» |
| 7 (IA-521) | Una formación distinta de la habitual en su último partido | «En su último partido con formación registrada, Sunderland salió con un 3-4-2-1; en 7 de los 8 anteriores usó el 4-2-3-1.» |
| 8 (IA-521) | Lo que ha hecho ante los equipos que hoy están donde está su rival en la tabla | «Ante los equipos que hoy ocupan los 6 primeros puestos, como Union St. Gilloise, Standard Liege ha sumado 3 puntos en 5 partidos: 1 victoria y 4 derrotas.» |
| 9 (IA-521) | La ronda del próximo partido, como la llama su reglamento | «X vuelve a jugar 3 días después, como visitante ante Y (UEFA Champions League, octavos de final).» |

Los ejemplos con X, y el de Bucaramanga (el del propio encargo, que no es un hecho deportivo confirmado), son ilustrativos. Los demás salen de lo medido en producción.

## Paso 1 · Rondas con su nombre y lo que deciden (IA-504)

- **El problema.** En una liga, el proveedor llama «Final» al cruce por el ascenso, la permanencia o un cupo. De 15 crónicas de esas eliminatorias (22-nov a 21-dic), 14 contaban una final.
- **Qué hace.** `config/competitions/round_words.yaml` dice, desde los reglamentos, cómo se llama cada eliminatoria y qué decide. Una eliminatoria de una liga sin reglamento no se nombra.
- **En la web.** Campo opcional `round_name` en el partido. La cabecera, el calendario y las páginas de equipo y de competición lo enseñan.

## Paso 2 · Copas (IA-505)

- **Qué pasa si empatan** y qué ronda juega el ganador: `fbi.competitions.tie_rules`, del reglamento.
- **La división de cada equipo:** `fbi.competitions.side_division`, por la liga que juega cerca del partido. Solo se dice cuando no es la misma.
- **Qué da el título:** `round_words.yaml` (`finals`), 28 copas con su fuente, solo para la temporada leída.

## Paso 3 · Partidos de menos y los que quedan (IA-515)

- **El problema.** Una distancia en puntos se contaba como si todos hubieran jugado lo mismo. En 136 de 455 crónicas de liga los dos equipos no habían jugado los mismos partidos, y ninguna lo decía.
- **Junto a cada distancia.** La comparación es siempre con el club que marca esa línea: el último de la zona de arriba, el primero de la de abajo, el líder o el segundo. Son las mismas filas de la tabla de las que sale la distancia (`fbi.ai.context.Stakes.measured`).
- **De los dos equipos.** Solo cuando el que ha jugado menos va por detrás o igualado y, con esos partidos, podría alcanzar al otro: hasta tres puntos por partido de diferencia.
- **Una sola vez.** Si el club que marca la línea es el rival de hoy, lo dice la frase de los dos equipos, que lo nombra. Con el líder o el segundo, lo dice la frase del propio equipo («a 2 puntos del líder con un partido menos»).
- **Los que quedan.** Desde los últimos cinco partidos de cada equipo en su fase y nunca antes de su segunda mitad, con el calendario completo. Con uno solo para los dos sigue la frase de siempre: «Es el último partido de los dos equipos…».
- **«La liga», no «la fase regular».** En una competición que es una sola liga según su reglamento (Premier, Championship, Bundesliga), el «Regular Season» del proveedor se cuenta como «la liga». En la Liga MX, la MLS o Colombia sigue siendo la fase regular.
- **Medido en producción (23-dic, solo lectura):** de 365 partidos de ocho días con tabla, 171 llevarían la nota junto a una distancia y 25 la frase de los dos equipos. Casi todos son de las ligas inglesas, con partidos aplazados por el invierno. Las diferencias: 518 de un partido, 91 de dos, 39 de tres, 7 de cuatro, 9 de cinco y una de siete.

### Dónde está

| Qué | Dónde |
|---|---|
| Filas de las que sale cada distancia | `fbi/ai/context.py` (`Stakes.measured`, `Stakes.games`) |
| Bloque `table_games` del paquete, que solo lee el código | `fbi/ai/packet.py` (`TABLE_GAMES`), `fbi/ai/views.py` (`CODE_BLOCKS`) |
| Hechos de la historia | `fbi/api/services/story.py` (`games_facts`, `played_facts`, `left_facts`) |
| Frases | `fbi/narrative/job.py` (`side_table`, `played_told`, `left_told`, `stage_told`) |
| «La liga» | `fbi/competitions/round_words.py` (`league_itself`) |

### Qué no cambia

- **Ningún modelo recibe el bloque nuevo.** El revisor de picks y el resumen leen el paquete de antes, con el mismo hash: no se paga ninguna revisión de más.
- **La crónica ya escrita no se pide otra vez.** La frase nueva la añade el código en la siguiente vuelta del trabajo.
- **La ficha del partido** no cambia: las frases llegan en la crónica, con referencias que no son hechos de la ficha (`P:table_games.<lado>`, `P:standings.<lado>.played`).

## Paso 4 · Lo decidido, lo que basta y de quién depende (IA-517)

- **El problema.** La crónica decía lo que un resultado movería «con los demás equipos en sus puntos de hoy», y solo de la siguiente fase decía quién estaba clasificado. El motor de escenarios del primer eje demuestra más y nadie lo leía: la última jornada de la primera fase de la QSL Cup (26 a 28-dic) tenía 26 demostraciones en sus lecturas y sus crónicas decían en qué puesto iba cada equipo.
- **Qué dice.** Lo que un equipo ya logró o ya perdió; lo que logra con una victoria o con un empate pase lo que pase en los demás partidos; lo que pierde con una derrota, o con cualquier cosa que no sea ganar; y, en los tres últimos partidos de su fase, los puntos que le bastan o si depende de otros.
- **Solo lo demostrado.** Son los certificados del motor: cuentan puntos y todo empate a puntos va contra la afirmación, así que ninguna depende de un criterio de desempate. Nunca una probabilidad.
- **Solo de la temporada como está.** Una lectura del motor dice de qué están hechas sus pruebas (`certified_from`): el reglamento, cada partido con su resultado, los puntos del proveedor y las sanciones. El paquete la usa si es igual a la de la temporada en ese momento (`scenario_store.proofs`). Con un resultado nuevo no se dice nada hasta la lectura siguiente; por eso el motor corre ahora cada hora y no cada seis. Desde IA-639 esa lectura se hace también al armar el paquete, si entró un resultado después de la última (`IA_639_LO_QUE_SE_JUEGA_LLEGA_A_TIEMPO.md`).
- **De quién depende, demostrado.** `scenarios.in_own_hands`: «depende de sí mismo» si, ganando todo lo que le queda, nadie puede igualarlo; «depende de otros» si, ganándolo todo, hay un desenlace real de los demás partidos que lo deja fuera. Si lo decidiría un desempate, no se dice nada.
- **Con qué palabras.** El título, el ascenso, el descenso y la clasificación a la siguiente fase, con su nombre cuando el reglamento lo da (la final, los cuartos de final, los cuadrangulares semifinales). Donde hay dos escalones (una fase de liga de la UEFA, la Liga MX, la MLS): «directamente, sin pasar por el playoff» y «como mínimo, un puesto en el playoff». Lo que aún no tiene palabras no se dice: las plazas internacionales, un playoff suelto y las ligas que se parten en tres grupos.
- **Sin repetir.** Si el motor habla de la siguiente fase de un equipo, no se repite lo que decía la tabla del proveedor (IA-376, IA-389), ni la frase más débil de lo que el partido movería hoy (IA-354).
- **Comprobado con temporadas cerradas.** Cada afirmación de «con este resultado…» se compara con lo que pasó cuando el partido terminó así, y cada «depende de sí mismo», con el equipo que después lo ganó todo. Argentina (Apertura 2026), MLS 2026 y Premier League 2025/26, día a día: 705 afirmaciones de partido y 46 de «depende de sí mismo», ninguna falsa.
- **Medido en producción (23-dic, solo lectura):** 109 temporadas con reglamento, 333 partidos de los próximos siete días leídos. Nueve llevarían frases, los nueve de la última jornada de la QSL Cup: 20 frases, revisadas una por una contra la tabla.

### Dónde está

| Qué | Dónde |
|---|---|
| La prueba de «depende de sí mismo» o «de otros» | `fbi/competitions/scenarios.py` (`in_own_hands`) |
| De qué están hechas las pruebas de una lectura, y el motor cada hora | `fbi/competitions/scenario_store.py` (`proofs`, `READING`, `EVERY_MINUTES`) |
| Bloque `match_stakes` del paquete, que solo lee el código | `fbi/ai/match_stakes.py`, `fbi/ai/match_stakes_store.py`, `fbi/ai/views.py` (`CODE_BLOCKS`) |
| Qué se cuenta de cada equipo (tres frases como mucho) | `fbi/ai/match_stakes.py` (`worded`, `claims`), `fbi/api/services/story.py` (`stakes_facts`) |
| Frases | `fbi/narrative/job.py` (`stakes_told`, `STAKE_WORDS`) |
| La comprobación con temporadas cerradas | `fbi/competitions/scenario_replay.py`, `python -m scripts.ia_scenarios replay` |

## Paso 4, segunda parte · El otro partido que decide, las tablas que calcula PrediGol y las ligas que se parten (IA-518)

- **El problema.** El ejemplo del dueño: «Ambos conservan opciones de alcanzar la final, pero necesitan combinar su resultado con lo que ocurra en el otro partido del grupo». La primera parte solo sabía decir «necesita otros resultados», sin decir cuáles.
- **Qué hace el motor.** En el último partido de un equipo en su tabla, y para cada resultado suyo, busca el **único** otro partido que entonces decide su puesto, pase lo que pase en los demás (`scenarios.with_one_other_match`). Juega uno por uno todos los desenlaces de los partidos que aún pueden moverlo (cinco como mucho: 243 desenlaces). De cada resultado de ese otro partido dice una de tres cosas: dentro, fuera o igualado a puntos.
- **No solo en un grupo de cuatro.** Vale para el último día de una liga cuando el título, el descenso o un cupo se deciden entre dos partidos. Si dos o más partidos tienen algo que decir, no se nombra ninguno y se cuenta lo de antes («necesita otros resultados»).
- **Cuatro frases.** «X necesita ganar y que A no gane a B para…» cuando solo le vale ganar; «Si gana, X… siempre que A no gane a B» cuando un empate también podría valerle; «Con un empate, X… si…» cuando ganar le basta por sí solo; «Aun perdiendo, X… si…» cuando le basta el empate.
- **Igualado a puntos.** Si un resultado del otro partido lo dejaría igualado a puntos por el puesto, se dice y se deja al reglamento: «terminaría igualado a puntos y decidirían los criterios de desempate». Nunca se da por clasificado ni por eliminado en ese caso.
- **El puesto en las tablas que calcula PrediGol.** Un equipo sin tabla del proveedor (IA-514) lleva el puesto de la tabla del motor, que ordena con el mismo reglamento: «es 2.º en su grupo» o «en la tabla». No se dice si comparte el puesto con otro club tras todos los criterios, ni antes de su primer partido. El motor no lee las dos copas que dan un punto más por los penaltis (EFL Trophy y Copa de la Liga escocesa): de esas no hay puesto.
- **El último partido de los dos.** Donde la tabla del proveedor no lo dice —una competición sin tabla, o una fase sin palabras propias, como los cuadrangulares de Colombia—, lo dice el motor si el reglamento fija cuántos partidos juega cada club: «Es el último partido de los dos equipos en su grupo».
- **Las ligas que se parten.** Trece ligas mandan a su mitad baja a otra fase (Austria, Suiza, Escocia, Dinamarca, Egipto…). El motor guarda una sola línea, la de arriba. La primera parte la habría contado como «la siguiente fase del torneo», y «ya no puede clasificarse para la siguiente fase» sería falso de un club que la juega en el otro grupo. Ahora solo se cuenta el grupo de arriba, y solo donde su reglamento lo nombra como el que juega por el título: «el grupo por el título». Del resto no se dice nada.
- **Dos correcciones de lo que lee el motor.**
  - Un partido abandonado o interrumpido guarda el marcador que llevaba, y el motor lo contaba como resultado. Ya no: solo cuentan los partidos terminados o decididos en los despachos, como en la tabla que calcula la web. El 23-dic había dos en la base de datos (Northern Premier League, 28-nov, abandonado con 2-3; Primera División de Chile, 31-ago, interrumpido con 0-1).
  - Las tablas del proveedor son las de su instantánea más nueva, como en el resto de la web, y no la más nueva de cada nombre. El 25 y el 26-nov el proveedor dio los grupos de la AFC Champions League Two sin nombre («#2» a «#8»); esas tablas se quedaron para siempre junto a las nuevas, y el motor comparaba sus puntos con una tabla del 26-nov. La repetición las tomaba por las finales: 32 afirmaciones «falsas» en una temporada que no tiene ninguna.
- **Dos fases con su nombre.** «Los dieciseisavos de final» y los octavos de la Copa Colombia, que el reglamento escribe «Fase II - Octavos de final».
- **Comprobado contra todos los desenlaces.** `with_one_other_match` se compara con la cuenta a mano de todas las maneras en que pueden terminar todos los partidos, en 640 tablas al azar. Y `scenario_replay` compara lo que el motor dijo del otro partido con el puesto final, con el resultado que ese partido tuvo; un «igualado a puntos» se compara con los puntos finales.
- **Comprobado con las temporadas de la base de datos (23-dic, solo lectura).** Las 119 temporadas con reglamento, leídas en los días anteriores a un último partido de una tabla: 3.793 afirmaciones de objetivo, 1.130 de partido, 273 de «depende de sí mismo», 28 del otro partido y 18 de «igualado a puntos». Ninguna falsa. Las 46 del otro partido salen de 13 temporadas: la AFC Champions League Two, las Nations League de la UEFA y de la Concacaf, la Liga Femenina, la Primera A, la Primera B y la Copa Colombia, Argentina, Brasil, la Liga MX y su Expansión, la Bundesliga 2025/26 y la Premier League 2025/26.
- **Así habría contado la última fecha de los cuadrangulares de diciembre de 2026** (la temporada leída seis horas antes de la jornada):
  - América de Cali – Bucaramanga: «America de Cali necesita ganar y que Deportivo Cali gane a Millonarios para clasificarse para la final; si Millonarios y Deportivo Cali empatan, terminaría igualado a puntos y decidirían los criterios de desempate.» «Si gana, Bucaramanga se clasifica para la final siempre que Millonarios no gane a Deportivo Cali; si Millonarios gana a Deportivo Cali, terminaría igualado a puntos y decidirían los criterios de desempate.» Bucaramanga ganó 1-2 y Millonarios empató 2-2: Bucaramanga jugó la final.
  - Santa Fe – Independiente Medellín: «Si gana, Santa Fe se clasifica para la final, pase lo que pase en el otro partido; con un empate o una derrota, ya no podrá clasificarse para la final.» «A Independiente Medellin le basta un empate para clasificarse para la final, pase lo que pase en el otro partido.» Santa Fe ganó 2-0.
- **Medido en producción (23-dic, solo lectura).** De los 333 partidos de los próximos siete días, ninguno tiene un único otro partido que decida: esta semana no sale ninguna frase del otro partido. Los nueve de la QSL Cup llevarían además el puesto de cada equipo («Lusail City es 1.º en la tabla») y «Es el último partido de los dos equipos en esta fase del torneo». El puesto del motor se comparó con la tabla que calcula la web en 24 temporadas: iguales en todas, salvo un puesto compartido de la QSL Cup, que no se cuenta.

### Dónde está

| Qué | Dónde |
|---|---|
| El otro partido que decide | `fbi/competitions/scenarios.py` (`settled_by_one_match`, `with_one_other_match`, `SWING_LIMIT`) |
| Lo nuevo de una lectura (forma 3) | `fbi/competitions/scenarios.py` (`read_table`: `zones`, `jugados`, `puesto_compartido`, `con_otro_partido`), `scenario_store.READING` |
| Solo cuenta el marcador de un partido que cuenta | `fbi/competitions/scenario_store.py` (`FIXTURES_SQL`) |
| El bloque: el otro partido de cada objetivo, sus equipos por nombre, si la tabla se parte | `fbi/ai/match_stakes.py` (`combo_of`, `splits`, `other_teams`), `fbi/ai/match_stakes_store.py` |
| Hechos de la historia | `fbi/api/services/story.py` (`stakes_facts`, `rank_facts`, `last_facts`) |
| Frases | `fbi/narrative/job.py` (`_stake_combo`, `side_table`, `last_told`) |
| La comprobación, solo de las últimas jornadas | `fbi/competitions/scenario_replay.py` (`last_rounds`), `python -m scripts.ia_scenarios replay --last-rounds` |

### Qué falta del paso 4

- **Las plazas internacionales.** De las 43 líneas de plaza internacional de los reglamentos, 37 dependen de algo de fuera de la tabla (el campeón de copa, el coeficiente): el motor no las afirma, y no se cuentan.
- **Los playoffs sueltos** (ascenso, permanencia), con su nombre.
- **La letra del grupo** («cuadrangular B»): hoy se dice «su grupo»; el nombre del sorteo está en cinco reglamentos.
- **Las tablas que suman fases** (la reclasificación, una tabla anual): no se cuentan.

## Paso 4, tercera parte · Las combinaciones de tres o más partidos, como tabla (IA-525)

- **El encargo.** El dueño: «Cuando corresponda, también debe calcular combinaciones de resultados de partidos simultáneos». El 23-dic se le preguntó si quería como tabla en la ficha las que no caben en una frase, y dijo que sí. Los datos los da Intelligence; la tabla la dibuja UX.
- **Cuándo hay tabla.** En el último partido de un equipo en su tabla, si lo que se juega depende también de otros partidos. El resto de los días, que son casi todos, el dato viene vacío.
- **Se cuenta, no se enumera.** Con seis partidos a la vez hay 729 combinaciones, y una lista así no se lee. Pero todas las que sirven tienen una sola cosa en común: que terminen por detrás bastantes rivales. Para cada resultado del equipo, la tabla dice:
  - si con eso ya entra, ya queda fuera o termina igualado con clubes que ya acabaron;
  - si no, **cuántos de qué rivales tienen que terminar por detrás** para que entre seguro, y cuántos como mínimo no pueden pasarlo;
  - de cada rival, los puntos que tiene, su partido y dónde lo deja cada resultado: por detrás, igualado o por encima. Si le quedan dos partidos, los puntos que necesita.
- **Igualados a puntos.** Entre los dos números deciden los criterios de desempate del reglamento, que la tabla trae en su orden. Si ninguna combinación basta sin ellos, también lo dice (`certain: false`), y entonces no da el primer número.
- **Un ejemplo real:** la última jornada de la fase liga de la Conference League, el 17-dic. El Getafe, 25.º con 4 puntos, necesitaba estar entre los 24 primeros. Ganando llegaba a 7 y tenían que quedar por detrás 5 de estos 10: Midtjylland, Braga y Mjällby (con 7), Hajduk Split (6), Kairat Almaty y Jablonec (5), Hearts, Iberia 1999, Pafos y CSKA Sofia (4). Empatando dependía de los criterios de desempate. Perdiendo, fuera. Ganó 1-2 en Ámsterdam.
- **Sin probabilidades.** No se dice cuántas combinaciones sirven ni qué parte del total son: se leería como una probabilidad, y no lo es.
- **Las guardas son las de la crónica.** Solo los objetivos que la crónica sabe nombrar, con sus mismas palabras (ahora viven en un módulo propio, `stake_words`), solo con un calendario que se sabe completo y nunca de una plaza que depende de algo de fuera de la tabla. Y sale de la misma lectura del motor que tomó el paquete del partido: la tabla y la crónica descansan en la misma prueba.
- **Comprobado contra todos los desenlaces.** En 900 tablas al azar, lo que dicen los dos números se compara con todas las maneras en que pueden terminar todos los partidos.
- **Comprobado con las temporadas de la base de datos (23-dic, solo lectura).** Las 119 temporadas con reglamento, en los días anteriores a un último partido: 205 casos, con 1.008 rivales. En 118 decidieron los puntos y en 87 hubo igualados por el puesto. **Ninguna afirmación falsa.** La mitad de los casos tiene tres rivales o menos; el que más, 17.

### Dónde está

| Qué | Dónde |
|---|---|
| Lo que un equipo necesita de los demás | `fbi/competitions/scenarios.py` (`needs_of_the_others`, `with_the_others`, `Needs`, `Rival`); en una lectura, `con_los_demas` (forma 4, `scenario_store.READING`) |
| La comprobación con temporadas cerradas | `fbi/competitions/scenario_replay.py` (`_needs_held`) |
| Las palabras de cada objetivo, de la crónica y de la tabla | `fbi/competitions/stake_words.py` |
| Lo que recibe la ficha | `fbi/api/services/combinations.py`, contrato `MatchReading.combinations` (`fbi/api/contracts/reading.py`), tipo `MatchCombinations` en `web/src/lib/api/v1/types_reading.ts` |
| Pruebas | `tests/unit/test_combinations_ia525.py`, `tests/integration/test_combinations_ia525.py` |

## Paso 5 · Rival directo dentro de la misma zona (IA-519)

- **Qué faltaba.** Desde IA-484 la crónica cuenta a dos equipos que una línea de la tabla separa («Sassuolo tiene 1 punto más que Parma, que está en zona de descenso»). De dos que la comparten no decía nada: cada uno tenía su frase, y ninguna decía los puntos entre ellos ni que el club de enfrente persigue lo mismo.
- **Qué dice ahora**, en el mismo sitio que la frase de IA-484 y nunca las dos a la vez:

  | Caso | Frase | Condiciones propias |
  |---|---|---|
  | Los dos fuera de toda zona y a 3 puntos o menos de la misma línea | «St Mirren y Dundee son rivales directos por la permanencia: los separa 1 punto.» · «…por el ascenso…» · «…por las plazas internacionales…» · «…por la clasificación a la siguiente fase…» | Los dos han jugado 10 partidos o más, y la línea no está decidida para ninguno |
  | Los dos en la misma zona | «Los dos equipos están en zona de descenso: los separa 1 punto.» | Ninguna: es la tabla como está |
  | Los dos en zona de ascenso o de descenso, en dos tipos de plaza | «X, en puestos de ascenso directo, tiene 1 punto más que Y, que está en puestos de playoff de ascenso.» | Ninguna: es la tabla como está |

- **La regla de «rivales directos», escrita.** Es un nombre que pone el código, así que solo sale cuando se cumple todo esto: los dos equipos están en la misma tabla; los separan 3 puntos o menos (una victoria); los dos están fuera de toda zona y a 3 puntos o menos de la misma línea (la zona de descenso por debajo, o la misma zona por encima); los dos han jugado al menos 10 partidos en esa tabla (antes una tabla dice poco: tras dos jornadas media liga está a 3 puntos de cualquier línea); y la línea no está decidida para ninguno de los dos, ni por la tabla ni por el motor de escenarios. Con las dos líneas igual de cerca no se dice nada; con una más cerca, esa.
- **Por qué no se llama así a dos equipos dentro de una zona.** El paquete no dice a cuántos puntos está cada uno de salir de ella: dos clubes diez puntos por encima del corte no pelean juntos por nada. De ellos se dice la tabla como está: la zona y los puntos entre los dos.
- **Qué no dice.** Nada del líder y el segundo: su frase de tabla ya cuenta la ventaja, y la del movimiento, quién sería líder. Nada de lo que el partido «decide»: eso es de IA-354 e IA-517.
- **Medido en producción (23-dic, solo lectura; los 204 partidos de seis días con un paquete de su fecha, 174 con los dos equipos en una tabla).** Junto a los 11 partidos que ya contaba IA-484, 9 nuevos: 5 por la permanencia (Sukhothai – BG Pathum United, Al Nasr – Khorfakkan, Hemel Hempstead – Chesham, Dundee – St Mirren, Harborough – Bedford), 1 por el ascenso (Fleetwood – Crewe), 2 en zona de ascenso (Maidstone – Billericay, Livingston – Stenhousemuir) y 1 en zona de descenso (Walton & Hersham – Hampton & Richmond). Las nueve, leídas contra su tabla. Ninguna de las 624 crónicas de esas dos semanas decía «rival directo»: el modelo no recibe la tabla.
- **Para UX: lo que decide un cruce, como código.** El partido lleva `round_name.decides`: `title`, `promotion` (cualquier ronda de un playoff de ascenso), `stay_up` (un playout entre clubes de la misma división), `place` (una plaza que las palabras nombran: una división, un torneo internacional, la fase o la edición siguiente), `position` (un puesto final: el tercero, el séptimo) o `advance` (quién sigue en el torneo). Lo tienen todas las eliminatorias con `decides_es`, las finales por un título y los partidos por el tercer puesto. Las palabras y el dibujo son de UX.
- **El código en todas las finales, y si el cruce es el último (IA-526, pedido por UX el 23-dic para «Campeón: X» y «Asciende X»).** El código solo llegaba con las rondas que tienen nombre propio. De las 68 finales de los últimos 200 días lo llevaban 6, y ninguna de la Primera A, la Liga MX, la Libertadores o el Mundial: allí la etiqueta del proveedor ya dice «Final» y el campo venía vacío. Ahora esas finales llegan con las palabras que la web ya usaba («Clausura · Final») y `decides: title`: 51 de las 68. Tres deciden otra cosa y 14 siguen sin código, porque ningún reglamento dice qué deciden (Allsvenskan, Eliteserien, Serie B de Brasil y otras). `title` llega solo en la final que da el título, en sus dos partidos si es a ida y vuelta, y nunca en una ronda anterior: una prueba lo comprueba en todos los reglamentos. La final de una clasificación al Mundial no lo lleva (da una plaza), ni la de un amistoso. El campo nuevo `round_name.last` dice que detrás de ese cruce no viene otro: con `promotion`, su ganador asciende; con `stay_up`, se salva.

### Dónde está

| Qué | Dónde |
|---|---|
| El hecho y su clase (`places`, `zone`, `direct`) | `fbi/api/services/story.py` (`rival_facts`, `_direct_rivals`, `_zone_decided`, `RIVAL_MIN_PLAYED`, `RIVAL_PLACES`) |
| Las frases | `fbi/narrative/job.py` (`rivals_told`, `_rivals_sharing`, `RIVAL_GOALS`) |
| El código de lo que decide un cruce | `config/competitions/round_words.yaml` (`decides`), `fbi/competitions/round_words.py` (`Decides`), `fbi/api/contracts/common.py` (`RoundName.decides`), `web/src/lib/api/v1/types.ts` |
| Pruebas | `tests/unit/test_direct_rivals_ia519.py`, `tests/unit/test_table_rivals_ia484.py` |

## Paso 6 · Calendario: descanso, carga, rachas y próximo partido (IA-520)

- **Qué faltaba.** La ficha del partido ya decía el descanso de cada equipo y su próximo partido; la crónica no. El 22-dic, en 41 partidos de una semana un equipo llegaba con tres días de descanso o menos y el otro con tres más, y lo decían 2 crónicas.
- **Qué dice ahora**, después de las frases de tabla, tres como mucho:

  | Qué | Cuándo | Frase |
  |---|---|---|
  | El descanso de los dos | El paquete lo marca (un equipo con menos de 3 días, o con 3 menos que el otro) y el que menos descansa tiene 4 días o menos | «Blackpool llega con 4 días de descanso y Huddersfield, con 7.» · «Los dos equipos llegan con 3 días de descanso.» |
  | La carga | El equipo jugó 2 partidos en los 7 días anteriores, o 4 en los 14 | «Es el tercer partido de Blackpool en una semana.» · «Es el quinto partido de X en dos semanas.» |
  | La racha de local o de visitante | Es al menos su tercer partido seguido en ese lado de la lista de partidos | «Es el tercer partido seguido de Dover como visitante.» |
  | El próximo partido | Es de otra competición y se juega 4 días después o antes | «X vuelve a jugar 3 días después, como visitante ante Y (UEFA Champions League).» (ilustrativo: esa semana no hubo ninguno) |

- **Solo de un calendario completo.** El calendario es el de TODAS las competiciones que el proveedor lista para el equipo, también las que PrediGol no sigue. Si la lista del equipo no se leyó hace poco o tiene un partido sin confirmar, no se dice nada de ese equipo: un partido que falte haría falsa cualquiera de estas frases. El descanso de los dos necesita los dos calendarios completos.
- **Hechos, no lecturas.** Días y partidos, contados de saque a saque y en días enteros (4,7 días son «5»). Nunca «llega cansado» ni «rotará». «Como local» y «como visitante» son las palabras de la lista de partidos: una final en campo neutral también tiene un local.
- **No es una ventaja.** Ningún modelo recibe estos hechos, y no entran en ningún pronóstico ni pick. El encargo lo dice así: «No conviertas estas circunstancias automáticamente en una ventaja predictiva: mide si realmente aportan información». Medirlo es el paso 11.
- **Cuáles se quedan cuando hay más de tres.** Por este orden: el próximo partido en otra competición, el descanso, la carga y las rachas. Se escriben en el orden natural: descanso, carga, racha, próximo partido.
- **Desde IA-521, cada frase en su sitio.** En la crónica que ven los lectores, el descanso de los dos se queda en la entradilla, y la carga, la racha y el próximo partido van al final del párrafo de su equipo, con las frases de los pasos 7 a 9 (tres por equipo como mucho). El límite de tres en la entradilla vale ya solo para la crónica por párrafos (v4).
- **Medido en producción (23-dic, solo lectura, con el código de este paso sobre los calendarios reales; los 204 partidos de seis días con un paquete de su fecha, 394 de 408 calendarios completos).** 42 partidos llevarían alguna frase, 10 de ellos dos: 15 de descanso, 14 equipos en su tercer partido de la semana y 26 en racha de local o de visitante (la más larga, el quinto seguido). Ninguno tenía otra competición a 4 días o menos: es la semana de Navidad; la anterior, la tenían 119 equipos. Las frases se leyeron una por una; la lectura encontró un «el tercer de» que no es español, corregido («el tercero de»). De los 26 partidos que el paquete marca por descanso, 11 no se cuentan: en todos, el que menos descansa tiene cinco días o más, y en nueve, una semana («7 días contra 10» no es noticia).
- **Los viajes** se añadieron después, con las coordenadas de los estadios: segunda parte de este paso (IA-524), más abajo.

- **Un paquete es de una fecha (corrección hallada al medir).** Tres partidos de la liga de Emiratos, aplazados de finales de octubre al 29-dic, seguían teniendo como paquete más nuevo el de octubre: su ficha contaba la tabla de octubre y «3,9 días de descanso» para un partido de dos meses después. Un paquete hecho para un saque a más de un día del que el partido tiene ahora ya no se lee (`reading.built_for_another_date`): ni la ficha, ni la lista de Inicio, ni la crónica. El partido queda sin lectura hasta que tiene un paquete de su fecha, como cualquier partido lejano. Un cambio de hora del mismo día no cuenta.

### Dónde está

| Qué | Dónde |
|---|---|
| El bloque que solo lee el código (`calendar_notes`, `calendar-notes-v1`; `v2` desde IA-521): la racha y el próximo partido con su rival | `fbi/ai/packet.py` (`CALENDAR_NOTES`, `_calendar_notes`, `_schedule`), `fbi/ai/views.py` (`CODE_BLOCKS`), `fbi/api/services/reading.py` (`PACKET_BLOCKS`) |
| Los hechos | `fbi/api/services/story.py` (`calendar_facts`, `CALENDAR_CODES`, `REST_TOLD_BELOW`, `NEXT_WITHIN`, `BUSY_WEEK`, `BUSY_FORTNIGHT`, `RUN_MIN`) |
| Las frases | `fbi/narrative/job.py` (`calendar_told`, `CALENDAR_CAP`) |
| Un paquete de otra fecha no se lee | `fbi/api/services/reading.py` (`built_for_another_date`, `MOVED`, `reading_basis`, `glances`) |
| Pruebas | `tests/unit/test_calendar_told_ia520.py`, `tests/unit/test_packet_of_its_date_ia520.py`, `tests/integration/test_calendar_notes_ia520.py` |

### Qué no cambia

Ni los avisos de descanso de la ficha, ni ningún paquete que lea un modelo: el bloque nuevo no llega a ninguno, así que no compra ninguna revisión ni reescribe ninguna crónica con el modelo. Las frases llegan a una crónica ya escrita sin volver a pedirla. La ficha solo cambia para un partido aplazado cuyo paquete es de otra fecha: deja de contar la de antes.

## Paso 6, segunda parte · Los viajes (IA-524)

- **El encargo.** «Viajes y congestión del calendario cuando existan datos.» No existían: ningún estadio tenía coordenadas. El 23-dic el dueño dijo que sí a cargarlas desde Wikidata, que es de dominio público.
- **Qué dice.** La distancia en línea recta entre el estadio donde el equipo juega como local y el del partido, desde 1.000 km y a la centena. Y la del partido anterior, si fue así de lejos y se jugó 4 días antes o menos. Van al final del párrafo de cada equipo.
- **Qué no dice.** Ni «viaje largo», ni cómo viajó, ni cuánto tardó, ni que llegue cansado: eso no lo sabe nadie aquí.
- **De quién es el viaje.** En un partido normal, del visitante. En campo neutral, de los dos, cada uno en su párrafo. De una selección, de nadie: no tiene un estadio del que salir.
- **La casa de un equipo es donde juega, no donde lo tiene apuntado el proveedor.** Se toma de sus partidos como local del último año: el estadio de la mayoría, con tres partidos o más. Kharkiv juega de local en Zhytomyr, a 542 km de su estadio.
- **El identificador de estadio del proveedor no basta.** En los últimos partidos en casa del Dinamo Zagreb apunta al Khalifa International Stadium de Catar, aunque el propio partido dice «Stadion Maksimir, Zagreb»: cada visitante de la liga croata habría «viajado» 4.000 km. Un identificador solo cuenta si el nombre o la ciudad que trae el partido lo confirman.
- **Y si algo no cuadra, no se dice nada.** Un partido que no es en campo neutral y se juega a más de 100 km de la casa del local; una copa o un amistoso que aún no dicen dónde se juegan; un equipo cuya casa no se sabe.
- **Los estadios.** Se cargaron el mismo 23-dic, y la carga se mejoró al ver lo que faltaba: `docs/owner/IA_076_ESTADIOS.md`, sección 8.
- **Cada noche se enlazan solos** los partidos nuevos con su estadio, con la tarea del catálogo. Antes era un mando manual.
- **Medido en producción (23-dic, solo lectura, con el código de este paso).** De los 3.204 partidos de clubes de treinta días, se conoce la distancia en 1.914, y 201 llevarían la frase. En las grandes ligas se conoce en todos: Premier (86 de 86), LaLiga (54 de 54), Serie A (55 de 55), Bundesliga, Liga MX y Primera A de Colombia (22 de 22); en la Champions, en 32 de 36. Las competiciones con más frases: Conference League (36), Champions (21), Europa League (21), la liga de India (18) y la Champions de Asia (14). Las distancias más largas, revisadas a mano una por una, son correctas. La frase del partido anterior la llevarían 78 partidos de 44 días: Manchester City, Real Madrid, Atlético de Madrid, Brighton, Getafe…
- **¿Ayuda a pronosticar?** Medido con el mismo método que las demás circunstancias: paso 11.

### Dónde está

| Qué | Dónde |
|---|---|
| La casa de un equipo, el estadio del partido y de quién es el viaje | `fbi/venues/trips.py` (`trips-v1`: `base_of`, `trips`, `load`) |
| El bloque que solo lee el código (`calendar_notes`, `calendar-notes-v3`: `trip` y `came`) | `fbi/ai/packet.py` (`_trips`, `_came`) |
| Los hechos | `fbi/api/services/story.py` (`calendar_trip`, `calendar_came`, `TRIP_KM`, `CAME_WITHIN`) |
| Las frases | `fbi/narrative/job.py` (`TRIPS_BY_CODE`, `_calendar_trip`, `_calendar_came`) |
| El enlace de cada noche | `fbi/ingestion/catalogue_refresh.py` (`link_grounds`) |
| Pruebas | `tests/unit/test_trips_ia524.py`, `tests/integration/test_trips_ia524.py` |

## Pasos 7, 8 y 9 · Rotaciones y planteamiento, rivales parecidos e importancia (IA-521)

- **Qué faltaba.** El encargo pide (5.2) «rendimiento frente a equipos de características similares», «cambios de entrenador o planteamiento», «posibles rotaciones, sin afirmarlas como confirmadas» e «importancia relativa de cada competición». Nada de eso llegaba a la crónica: el corte por fuerza del rival existía solo como estadística interna, y las rotaciones y la formación, como hechos privados apagados.
- **Qué dice ahora**, al final del párrafo de cada equipo, tres frases como mucho:

  | Qué | Cuándo | Frase |
  |---|---|---|
  | Lo que ha hecho ante los equipos del nivel de su rival | Liga con tabla de 9 equipos o más, los dos en la misma tabla, y 5 partidos o más ante los equipos que hoy están en el tercio de la tabla donde está el rival | «Ante los equipos que hoy ocupan los 6 primeros puestos, como Union St. Gilloise, Standard Liege ha sumado 3 puntos en 5 partidos: 1 victoria y 4 derrotas.» · «Ante los otros equipos que hoy van del 9.º al 16.º puesto, como Woking, Aldershot Town ha sumado 8 puntos en 7 partidos: 2 victorias, 2 empates y 3 derrotas.» |
  | Lo que hicieron sus alineaciones con poco descanso | Llega con 4 días o menos; en seis meses jugó 5 veces o más con ese descanso y 5 o más con uno mayor, y con poco descanso repitió de media un titular y medio menos | «Leyton Orient juega con 4 días de descanso: en los últimos seis meses, las 15 veces que tuvo 4 días o menos repitió de media 4,8 de los 11 titulares del partido anterior; con más descanso, 8,0.» |
  | Una formación distinta de la habitual | De sus últimos diez partidos, 6 o más tienen formación en el acta; una formación llena el 70 % o más, y la del último es otra | «En su último partido con formación registrada, Sunderland salió con un 3-4-2-1; en 7 de los 8 anteriores usó el 4-2-3-1.» |
  | La ronda del próximo partido | La frase del próximo partido del paso 6, con la ronda como la llama el reglamento de esa competición | «X vuelve a jugar 3 días después, como visitante ante Y (UEFA Champions League, octavos de final).» (ilustrativo: esa semana no hubo ninguno) |

- **Dónde va cada frase (cambia el paso 6).** Lo que es del partido se queda en la entradilla: la tabla, lo que decide, el rival directo y el descanso de los dos. Lo que es de un solo equipo va al final de su párrafo, en este orden: rivales parecidos, carga, rotación, formación, racha y próximo partido. Cuando hay más de tres se quedan, por este orden, el próximo partido, la rotación, los rivales parecidos, la carga, la formación y la racha. La crónica por párrafos (v4, que los lectores aún no ven) no tiene un párrafo por equipo: allí el calendario sigue en la entradilla, como en el paso 6, y los rivales parecidos no se cuentan.
- **Rivales parecidos (paso 8).** La tabla se parte en tres por puestos enteros: el primer tercio, el último y los de en medio (en una liga de 20, los 6 primeros, del 7.º al 14.º y los 6 últimos). «Parecidos» son los equipos que HOY están en el tercio del rival, y la frase lo dice con esos puestos. Cuenta los partidos de esta fase, el del propio rival incluido si ya se jugó. Solo se cuenta cuando los resultados guardados del equipo son, victoria por victoria, los partidos que cuenta su fila de la tabla: si falta un resultado o sobra uno de otra fase, no se suma nada. Partidos y cómo terminaron; nunca «se le dan bien» ni «sufre ante».
- **Rotaciones (paso 7).** Lo que hicieron las alineaciones del propio equipo en los últimos seis meses, con cuántas veces: una regularidad de su historial, no una alineación anunciada. Ninguna frase dice que vaya a rotar. El hecho privado del plan pedía 3 veces; al lector se le cuenta desde 5. El paquete guarda números enteros (veces y titulares repetidos) y la media se redondea una sola vez.
- **Planteamiento (paso 7).** Lo que dicen las actas del proveedor: la formación del último partido que la tiene y la que más usó en los anteriores. Nunca por qué cambió. Un acta sin formación (una de cada tres) cuenta como «sin formación», no como una formación.
- **Cambio de entrenador (paso 7): no lo escribe el código.** El entrenador sale del acta de cada partido, y las actas dicen que el proveedor cambió el nombre, no cuándo cambió el entrenador. Medido el 23-dic sobre 550 equipos de una semana: 79 con un posible cambio reciente, 22 con las condiciones más estrictas. Comprobado en la web: en Huddersfield, Martin Drury dirige al equipo desde marzo de 2026 ([club](https://www.weareterriers.com/p/martin-drury-announced-as-new-huddersfield), [BBC](https://www.bbc.com/sport/football/articles/cq1mm02pdjr7o)), y las actas nombraron a Liam Manning hasta el 3 de octubre y a Drury solo desde el 26 de noviembre; en Arouca, Vítor Severino sucedió a Vasco Seabra a primeros de octubre ([A Bola](https://www.abola.pt/noticias/oficial-vasco-seabra-termina-ligacao-ao-arouca-2026100409055325071), [RTP](https://www.rtp.pt/noticias/futebol-nacional/vitor-severino-sucede-a-vasco-seabra-no-comando-tecnico-do-arouca_d1769525)) y las actas lo nombran en solo 2 de los partidos jugados desde entonces. Una frase «tiene entrenador nuevo desde hace N partidos» sería falsa en los dos. Un cambio de entrenador se cuenta como noticia, con su fuente, cuando la investigación lo encuentra; que las actas disparen esa búsqueda es del quinto eje (noticias y fuentes).
- **Importancia: la regla escrita (paso 9).**
  1. La crónica nunca dice que un partido o una competición «importa más» o «menos», ni que un equipo «prioriza» una. Eso es una opinión y nadie la ha medido.
  2. Dice, y solo cuando está comprobado, aquello por lo que un partido pesa: lo que decide, demostrado por el motor (paso 4); la ronda y lo que decide el cruce, según el reglamento (paso 1); si es a partido único o a ida y vuelta y qué pasa si empatan (paso 2); lo que queda de la fase (pasos 3 y 4); la división de cada equipo, en una copa (paso 2); y lo que le espera a cada equipo en otra competición a 4 días o menos: rival, competición y ronda (pasos 6 y 9).
  3. La ronda del próximo partido se llama como la llama el reglamento de su competición. El «Final» de una liga solo se nombra cuando el reglamento dice qué final es (el playoff de ascenso no es «la final»), y en una competición de la que no se sabe si es liga o copa no se nombra. Si nadie puede llamarla por su nombre, se dice solo la competición.
  4. Si una competición pesa más que otra para un equipo es algo que se mide (paso 11); no se afirma.
- **No es una ventaja.** Ningún modelo recibe estos hechos y no entran en ningún pronóstico ni pick. Medir si aportan información es el paso 11.
- **Medido en producción (23-dic, 2:12 a. m. en Colombia, solo lectura, con el código de este paso: los 204 partidos de seis días, cada uno con el paquete que se haría en ese momento; 98 segundos en total).**
  - *Rivales parecidos.* 174 partidos tienen tabla, y en los 348 equipos los resultados guardados cuadran con su fila. 262 equipos llevan frase (5 partidos o más ante el tercio del rival) y 86 no (4 o menos). Una comprobada a mano contra la tabla y los 15 partidos del equipo: Standard Liège ante los seis primeros de la liga belga perdió con Gent, Charleroi, Genk y Anderlecht y ganó al Club Brugge: 3 puntos en 5 partidos.
  - *Rotaciones.* 38 equipos llegan con 4 días o menos; 36 tienen historial de alineaciones; 5 llevan frase (Olympiakos, Leyton Orient, Wycombe, Mansfield Town y Barnet).
  - *Formación.* 23 equipos salieron en su último partido con una formación distinta de la habitual.
  - *Ronda del próximo partido.* Ningún equipo tiene esa semana otra competición a 4 días o menos (es la semana de Navidad): la frase se probó con las etiquetas reales de las rondas («Round of 16», «League Stage - 6», «Promotion Play-offs - Final»…).
  - *En total.* 155 de los 204 partidos llevarían alguna frase del calendario o de este paso. Por equipo: 242 con una frase, 35 con dos y 6 con tres. Las frases se leyeron; la lectura cambió la de la formación («en 7 de los 9 últimos» incluía el propio último partido: ahora «en 7 de los 8 anteriores»).

### Dónde está

| Qué | Dónde |
|---|---|
| El bloque que solo lee el código (`table_record`, `table-record-v1`): el tercio del rival y los partidos ante sus equipos | `fbi/ai/packet.py` (`TABLE_RECORD`, `table_third`, `record_against`, `_table_record`, `RECORD_SQL`), `fbi/ai/views.py` (`CODE_BLOCKS`), `fbi/api/services/reading.py` (`PACKET_BLOCKS`) |
| El historial de alineaciones y la ronda del próximo partido (`calendar_notes`, ahora `calendar-notes-v2`) | `fbi/ai/packet.py` (`_rotation`, `_calendar_notes`), `fbi/ai/minutes_facts.py` (`rotation_pairs`) |
| Las formaciones, que la lectura de la API ya recibe | `fbi/api/services/reading.py` (`PACKET_SQL`: `dossier.tactics.<lado>.formations`) |
| Los hechos | `fbi/api/services/story.py` (`record_facts`, `formation_facts`, `calendar_facts`; `RECORD_MIN`, `ROTATION_PAIRS`, `ROTATION_DROP`, `ROTATION_REST`, `FORMATION_MIN`, `FORMATION_SHARE`) |
| Las frases y dónde va cada una | `fbi/narrative/job.py` (`side_told`, `sides_apart`, `_record`, `_calendar_rotation`, `_formation`, `_next_round`, `SIDE_CAP`; `calendar_told`, `code_told`, `validate`) |
| Pruebas | `tests/unit/test_side_told_ia521.py`, `tests/integration/test_side_told_ia521.py`, `tests/unit/test_calendar_told_ia520.py`, `tests/integration/test_calendar_notes_ia520.py` |

### Qué no cambia

Ningún paquete que lea un modelo: los bloques nuevos no llegan a ninguno, así que no compran ninguna revisión ni reescriben ninguna crónica con el modelo. Las frases llegan a una crónica ya escrita sin volver a pedirla, y las frases del modelo no se tocan: las del código van detrás, marcadas como suyas. La ficha del partido no cambia.

## Corrección del paso 7 · Una hoja de titulares guardada en el lado del rival (IA-523)

**Qué pasaba.** El proveedor guarda a veces las dos hojas de titulares de un partido, y las estadísticas de sus jugadores, en el equipo contrario. El 23-dic-2026 eran 11 de los 16.608 partidos terminados de 185 días con hoja: diez del EFL Trophy (seis del 6 de octubre, uno del 3 de noviembre y tres del 10 de noviembre) y UCD – Drogheda United (7 de noviembre, Premier Division de Irlanda). Leído como está guardado, el equipo sale esa noche con los once de su rival: «no repite» a nadie del partido anterior ni hacia el siguiente, y dos pares de su historial de rotación cuentan cero.

**A quién tocaba.** A dos de los cinco equipos de los que la crónica iba a contar la rotación esa semana: Wycombe (un partido al revés) y Mansfield Town (dos). Sus crónicas se escriben el 25 de diciembre: ningún lector vio las cifras erróneas. Se encontró al contestar a PM, que había medido el mismo error del proveedor en el historial de los jugadores (`sides-v2`).

**La regla (`fbi.ai.minutes_facts.straightened`, `minutes-facts-v2`).** De cada partido se leen las dos hojas. La del equipo es la del otro lado cuando sus propios partidos lo dicen: de los once guardados en su lado, 2 o menos fueron titulares en alguno de sus tres partidos anteriores o siguientes con once titulares, y 6 o más de los guardados en el lado del rival sí. En los 11 partidos hallados, la hoja guardada en el lado del equipo no compartía ningún titular con ellos.

- Un cambio real de los once (una noche de copa con los suplentes) comparte pocos con las dos hojas y no se toca.
- Un partido con menos de dos alineaciones completas alrededor tampoco: no hay con qué decidir.
- Todos los testigos son partidos del mismo historial, terminados antes del momento en que se hace el paquete. Nada posterior se lee.

**Medido en producción con la rama (23-dic, 5:53 a. m. en Colombia; 36 equipos con 4 días o menos de descanso en seis días):**

| Equipo | Partidos leídos del otro lado | Antes: con poco descanso y con más | Después | La frase |
|---|---|---|---|---|
| Wycombe | 1 | 5,2 y 6,8 | 5,5 y 7,1 | Sigue, con las cifras corregidas |
| Mansfield Town | 2 | 5,3 y 6,8 | 6,3 y 7,4 | Deja de decirse: la diferencia ya no llega a 1,5 |
| Leicester | 1 | 6,9 y 7,2 | 7,0 y 7,6 | No se decía ni se dice |
| Leyton Orient, Barnet, Olympiakos | 0 | — | Igual | Sigue |

**Lo que no cubre, a propósito.** Es la lectura de este módulo, no una corrección de los datos: la formación, el banquillo y los goles por jugador siguen leyendo la hoja como está guardada. La corrección para todos los lectores es `sides-v2`, de Plan PM, con una tabla de partidos corregidos; cuando esté en `main`, este módulo lee esa tabla y deja su regla. La medición del paso 11 se hizo con `minutes-facts-v1`: 11 partidos entre 16.608 no cambian su veredicto, y la repetición de junio de 2027 ya usa la lectura nueva.

| Qué | Dónde |
|---|---|
| Las dos hojas de cada partido y la regla | `fbi/ai/minutes_facts.py` (`APPEARANCES_SQL`, `Game.theirs`, `straightened`, `REVERSED_OWN`, `REVERSED_THEIRS`, `WITNESSES`) |
| Pruebas | `tests/unit/test_minutes_facts.py`, `tests/integration/test_reversed_sheets_ia523.py` |
| La medición en producción (solo lectura) | `/root/ia351/sides_rot.py` (los 11 partidos) y `measure523.py` (antes y después) |

## Paso 11 · Medir qué aporta cada circunstancia (IA-522)

- **El encargo.** «No conviertas estas circunstancias automáticamente en una ventaja predictiva: mide si realmente aportan información.» Las frases de los pasos 5 a 9 son hechos y se cuentan aporten o no; esto mide si, además, ayudarían a acertar el resultado.
- **Cómo se mide** (protocolo `context-ab-v1`, escrito antes de mirar ningún resultado; es el mismo método con que el plan midió el descanso real, `rest-ab-v1`):
  - **Mismo modelo, mismos partidos, un dato más.** El modelo de resultado de producción con sus ocho datos, contra el mismo modelo con un dato añadido: la circunstancia. Una prueba por circunstancia.
  - **Hacia delante.** Cada bloque de 14 días se pronostica con modelos ajustados solo a partidos cuyo resultado ya se conocía.
  - **La nota** es la pérdida logarítmica del 1X2 (cuanto más baja, mejor). La incertidumbre se calcula remuestreando días enteros.
  - **Ocho preguntas a la vez (diez desde IA-524)**, así que el intervalo que decide es más exigente que el del 95 % (corrección de Bonferroni: 99,4 % con ocho y 99,5 % con diez).
  - **Veredicto, por aritmética:** *prometedora* (el intervalo entero mejora y la mejora es de 0,0005 o más por partido), *perjudicial* (el intervalo entero empeora) o *sin evidencia* (lo demás; siempre con menos de 2.000 partidos pronosticados o con menos de 200 que lleven la circunstancia).
  - **Al lado, sin ser veredicto:** en los partidos que llevan la circunstancia, los puntos que sumó el equipo que la lleva frente a los que esperaba el modelo.
- **Qué es cada circunstancia: exactamente lo que cuenta la crónica.** El guion reconstruye, para cada partido ya jugado y con datos de antes del saque, el calendario de cada equipo, sus alineaciones, sus formaciones y su tabla, y le pregunta al código de la crónica qué habría contado. Un partido «lleva» una circunstancia cuando su crónica la habría dicho.

  | Circunstancia | Qué es | Paso |
  |---|---|---|
  | Menos descanso | El equipo del que se cuenta el descanso: llega con menos que su rival | 6 |
  | Carga | Su tercer partido en una semana, o el quinto en dos | 6 |
  | Racha de local o visitante | Al menos el tercero seguido en ese lado | 6 |
  | Próximo partido | Vuelve a jugar a 4 días o menos en otra competición | 6 |
  | Rotación | Llega con 4 días o menos y su historial muestra que entonces repite menos titulares | 7 |
  | Formación | Salió en su último partido con una formación distinta de la habitual | 7 |
  | Rivales parecidos | Puntos por partido ante el tercio de la tabla de su rival, menos sus puntos por partido en toda la tabla; el del local menos el del visitante | 8 |
  | Rivales de tabla | Los dos equipos a cada lado de una línea, o a 3 puntos de la misma (del partido, no de un equipo) | 5 |
  | Viaje (IA-524) | Juega a 1.000 km o más de su estadio | 6 |
  | Viene de lejos (IA-524) | Jugó su partido anterior a 1.000 km o más de su estadio, hace 4 días o menos | 6 |

- **Muestra.** Los partidos terminados desde el 1 de julio de 2026 (la temporada europea en curso y la segunda mitad de las ligas de año natural) con los datos que leyó producción y el calendario completo de los dos equipos. La ventana se fijó antes de correr.
- **Qué no demuestra.** No es una causa: un equipo con poco descanso es también un equipo que juega en Europa. Una circunstancia que llevan pocos partidos mueve muy poco la nota media, y «sin evidencia» quiere decir «no hay pruebas suficientes», no «no influye»; por eso se da la diferencia mínima que la muestra habría podido ver. Y «prometedora» no enciende nada: usar una circunstancia en un pronóstico o en un pick es del séptimo eje y necesita su propia puerta.

- **Resultado (23-dic-2026; la muestra se sacó de producción, en solo lectura, a las 3:25 a. m. en Colombia).** 24.242 partidos terminados desde el 1 de julio; 18.702 con los datos que leyó producción; 13.568 con el calendario completo de los dos equipos; 12.059 pronosticados en 11 bloques. La pérdida logarítmica del modelo en ellos, 0,9995.

  | Circunstancia | Partidos que la llevan | Cambio en la nota del modelo al darle el dato (intervalo que decide) | Lo que la muestra habría visto | En esos partidos: puntos por partido del equipo que la lleva, frente a los que esperaba el modelo | Veredicto |
  |---|---|---|---|---|---|
  | Menos descanso | 2.548 | +0,00016 (de −0,00020 a +0,00053) | 0,00047 | 1,60 frente a 1,56 (+0,04; de −0,01 a +0,09) | Sin evidencia |
  | Carga | 2.079 | +0,00028 (de −0,00004 a +0,00064) | 0,00044 | 1,53 frente a 1,51 (+0,02; de −0,03 a +0,07) | Sin evidencia |
  | Racha de local o visitante | 1.961 | +0,00011 (de −0,00023 a +0,00049) | 0,00048 | 1,44 frente a 1,44 (0,00; de −0,07 a +0,06) | Sin evidencia |
  | Próximo partido | 1.519 | +0,00026 (de −0,00026 a +0,00098) | 0,00081 | 1,58 frente a 1,56 (+0,02; de −0,04 a +0,08) | Sin evidencia |
  | Rotación | 1.142 | +0,00031 (de −0,00001 a +0,00071) | 0,00047 | 1,59 frente a 1,55 (+0,03; de −0,04 a +0,11) | Sin evidencia |
  | Formación | 716 | +0,00038 (de −0,00018 a +0,00094) | 0,00073 | 1,43 frente a 1,41 (+0,02; de −0,07 a +0,11) | Sin evidencia |
  | Rivales parecidos | 818 | +0,00134 (de −0,00111 a +0,00415) | 0,00344 | 1,67 frente a 1,65 (+0,02; de −0,07 a +0,12) | Sin evidencia |
  | Rivales de tabla | 987 | +0,00016 (de −0,00043 a +0,00079) | 0,00079 | Empates: 25,9 % frente al 25,3 % esperado (+0,6 puntos; de −2,2 a +3,1) | Sin evidencia |
  | Viaje (IA-524) | 1.222 | +0,00028 (de −0,00044 a +0,00120) | 0,00106 | 1,13 frente a 1,15 (−0,02; de −0,09 a +0,05) | Sin evidencia |
  | Viene de lejos (IA-524) | 456 | −0,00006 (de −0,00043 a +0,00030) | 0,00048 | 1,72 frente a 1,60 (+0,12; de −0,01 a +0,25) | Sin evidencia |

  Un cambio positivo quiere decir que el modelo puntúa peor con el dato. «Lo que la muestra habría visto» es la mejora más pequeña que estos partidos habrían detectado ocho veces de cada diez.

- **Las dos de los viajes se añadieron el mismo día (IA-524, protocolo `context-ab-v3`),** sobre la misma muestra de 13.568 partidos, de los que se conoce el viaje en 8.466. Con diez preguntas a la vez, el intervalo que decide sube al 99,5 %; las ocho de antes se repitieron con él y sus veredictos no cambian (en la tabla siguen sus intervalos de la primera medición).
- **Qué quiere decir.** Ninguna de las diez mejora el pronóstico del resultado. En los partidos que las llevan, los equipos sumaron los puntos que el modelo ya esperaba: en las ocho primeras la diferencia nunca pasa de 0,04 puntos por partido, y el cero queda siempre dentro del intervalo. La mayor, la del equipo que viene de lejos (+0,12, a su favor), sale de 423 partidos y también puede ser cero. Lo que el calendario, las alineaciones y la tabla dicen de un partido sirve para contarlo; con esta muestra, no para pronosticarlo mejor. Ninguna entra en ningún pronóstico ni pick.
- **La formación, los rivales parecidos y los rivales de tabla tienen una muestra más corta.** Las tablas, los resultados y las actas «como estaban antes del saque» solo existen desde octubre: entre 3.624 y 5.156 partidos pronosticados, frente a 12.059. La medición se repite con la temporada entera, en junio de 2027.
- **La primera versión del protocolo se corrigió, y queda dicho.** `context-ab-v1` preguntaba a cada modelo por todos los bloques. En su primera corrida dio «perjudicial» a esas tres circunstancias, con pérdidas de 0,04 a 0,06 por partido que un solo dato no puede costar: los modelos se habían ajustado con un puñado de partidos que las llevaban (no había tablas ni actas antes de octubre) y se les preguntó por cientos, mientras que en esos mismos partidos los equipos sumaban lo esperado. La versión 2 (`context-ab-v2`) solo pregunta a un modelo por una circunstancia cuando al ajustarse la ha visto 200 veces o más. La regla sale de ese fallo, no de ningún resultado. Las dos corridas usan la misma muestra de 13.568 partidos; para las cinco circunstancias del calendario, que están en toda la ventana, el resultado es el mismo en las dos.
- **Cómo se repite.** `python -m scripts.context_ab run --since 2026-07-01 --out resultado.json --observations muestra.jsonl` lee producción y deja la muestra; `python -m scripts.context_ab replay --observations muestra.jsonl` repite las diez pruebas sobre ella sin leer la base de datos (10 segundos).

### Dónde está

| Qué | Dónde |
|---|---|
| El protocolo, las diez pruebas y la aritmética del veredicto (puro) | `fbi/research/context_ab.py` (`PROTOCOL`, `CIRCUMSTANCES`, `Protocol`, `run`, `verdict_of`, `carried`) |
| La reconstrucción de cada partido con el código de la crónica, y el mando | `scripts/context_ab.py` (`content_of`, `inputs_of`, `next_played`): `python -m scripts.context_ab run --since 2026-07-01 --out resultado.json` |
| Pruebas | `tests/unit/test_context_ab_ia522.py` (mundos inventados donde se sabe qué circunstancia mueve el resultado) |
| Quién puede leer el calendario y las tácticas | `tests/unit/test_calendar_isolation.py`, `tests/unit/test_context_isolation.py` |

Solo lee: la conexión es de solo lectura, no entrena ningún modelo que lea producción y no cambia ninguna crónica, pick ni página.

## Lo que falta del eje

| Qué | Por qué queda | Cuándo |
|---|---|---|
| Del paso 4: el cupo internacional que decide la tabla, el playoff suelto de ascenso o permanencia, los otros grupos de las ligas que se parten y la letra del grupo | En diciembre ninguna liga está en ese punto; las ligas se parten en marzo | Antes del 1 de marzo de 2027: lectura `lo-que-se-juega-resto-2027` del calendario, desde el 1 de febrero |
| Paso 10: mejores terceros y segundos de varios grupos, y el punto de más por ganar la tanda | Ningún torneo lo usa antes del 19 de junio de 2027 | Antes del 1 de junio de 2027: lectura `mejores-terceros-2027`, desde el 1 de marzo |
| Del paso 4: dibujar en la ficha la tabla de combinaciones | El dato ya está en la API (IA-525); el dibujo es de UX | Antes de la última jornada de la fase liga de la Champions, a finales de enero de 2027 |
| Del paso 7: el cambio de entrenador | Las actas no dicen cuándo cambió | Quinto eje, como noticia con fuente |
| Del paso 6: el descanso en amistosos de pretemporada | El calendario del proveedor puede no listar todos los amistosos | Tercer eje: medir cuántos faltan |
| Paso 11: repetir la medición | Tres circunstancias solo tienen datos desde octubre | Junio de 2027, con la temporada entera |

El detalle, en el documento del proyecto `claude/REVISION_EJE_2_QUE_SE_JUEGA_20261222.md`.

**Las dos primeras filas tienen fecha y no dependen de que nadie se acuerde.** Están en el calendario de lecturas (`config/competitions/review_calendar.yaml`). La del paso 10 (`mejores-terceros-2027`): el mensaje de la mañana «Competiciones por revisar» lo dice desde el 1 de marzo de 2027, todos los días, hasta que un cambio lo cierre; se necesita antes del 1 de junio, porque la Copa de África empieza el 19 (CAF). Los torneos que lo usan: la Copa de África (cuatro mejores terceros de seis grupos), la League Cup de Escocia (tres mejores segundos de ocho grupos, en julio), la Copa Asiática (diciembre de 2027) y la AFC Challenge League. Hasta entonces esas plazas siguen como hoy: la crónica dice el puesto y nunca que alguien se clasifica como mejor tercero.

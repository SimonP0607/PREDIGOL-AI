# IA-504, IA-505, IA-515, IA-517, IA-518, IA-519 e IA-520 · Segundo eje: qué se juega en cada partido

**Estado (23-dic-2026): los pasos 1 a 3 del orden que aprobó el dueño, desplegados; el paso 4 (IA-517 e IA-518), fusionado (#1011); los pasos 5 y 6 (IA-519 e IA-520), en un solo PR. Sin interruptor, sin migración y sin gasto de Claude: todo lo escribe el código.**

El dueño pidió el 22-dic que la crónica explique con precisión qué se juega cada partido, y que solo publique lo que esté comprobado: «Quiero que Intelligence haga las matemáticas internamente y después traduzca esas conclusiones a lenguaje futbolístico comprensible». Esta guía se amplía con cada paso del eje.

## Qué dice ya la crónica

Las frases de abajo van al final de la entradilla. Las escribe el código, no el modelo: el modelo no recibe esos hechos y no puede cambiarlos.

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
- **Solo de la temporada como está.** Una lectura del motor dice de qué están hechas sus pruebas (`certified_from`): el reglamento, cada partido con su resultado, los puntos del proveedor y las sanciones. El paquete la usa si es igual a la de la temporada en ese momento (`scenario_store.proofs`). Con un resultado nuevo no se dice nada hasta la lectura siguiente; por eso el motor corre ahora cada hora y no cada seis.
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
- **Combinaciones de tres o más partidos:** no caben en una frase que se pueda comprobar leyendo.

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
- **Medido en producción (23-dic, solo lectura, con el código de este paso sobre los calendarios reales; los 204 partidos de seis días con un paquete de su fecha, 394 de 408 calendarios completos).** 42 partidos llevarían alguna frase, 10 de ellos dos: 15 de descanso, 14 equipos en su tercer partido de la semana y 26 en racha de local o de visitante (la más larga, el quinto seguido). Ninguno tenía otra competición a 4 días o menos: es la semana de Navidad; la anterior, la tenían 119 equipos. Las frases se leyeron una por una; la lectura encontró un «el tercer de» que no es español, corregido («el tercero de»). De los 26 partidos que el paquete marca por descanso, 11 no se cuentan: en todos, el que menos descansa tiene cinco días o más, y en nueve, una semana («7 días contra 10» no es noticia).
- **Los viajes: no se cuentan.** La tabla de coordenadas de los estadios (`core.venue_geo`) sigue vacía. Cargarla es la tarea PM-07-02 del Plan PM, que espera la decisión DM-09; sin distancias no hay nada comprobado que decir.

- **Un paquete es de una fecha (corrección hallada al medir).** Tres partidos de la liga de Emiratos, aplazados de finales de octubre al 29-dic, seguían teniendo como paquete más nuevo el de octubre: su ficha contaba la tabla de octubre y «3,9 días de descanso» para un partido de dos meses después. Un paquete hecho para un saque a más de un día del que el partido tiene ahora ya no se lee (`reading.built_for_another_date`): ni la ficha, ni la lista de Inicio, ni la crónica. El partido queda sin lectura hasta que tiene un paquete de su fecha, como cualquier partido lejano. Un cambio de hora del mismo día no cuenta.

### Dónde está

| Qué | Dónde |
|---|---|
| El bloque que solo lee el código (`calendar_notes`, `calendar-notes-v1`): la racha y el próximo partido con su rival | `fbi/ai/packet.py` (`CALENDAR_NOTES`, `_calendar_notes`, `_schedule`), `fbi/ai/views.py` (`CODE_BLOCKS`), `fbi/api/services/reading.py` (`PACKET_BLOCKS`) |
| Los hechos | `fbi/api/services/story.py` (`calendar_facts`, `CALENDAR_CODES`, `REST_TOLD_BELOW`, `NEXT_WITHIN`, `BUSY_WEEK`, `BUSY_FORTNIGHT`, `RUN_MIN`) |
| Las frases | `fbi/narrative/job.py` (`calendar_told`, `CALENDAR_CAP`) |
| Un paquete de otra fecha no se lee | `fbi/api/services/reading.py` (`built_for_another_date`, `MOVED`, `reading_basis`, `glances`) |
| Pruebas | `tests/unit/test_calendar_told_ia520.py`, `tests/unit/test_packet_of_its_date_ia520.py`, `tests/integration/test_calendar_notes_ia520.py` |

### Qué no cambia

Ni los avisos de descanso de la ficha, ni ningún paquete que lea un modelo: el bloque nuevo no llega a ninguno, así que no compra ninguna revisión ni reescribe ninguna crónica con el modelo. Las frases llegan a una crónica ya escrita sin volver a pedirla. La ficha solo cambia para un partido aplazado cuyo paquete es de otra fecha: deja de contar la de antes.

## Lo que falta del eje

Lo que queda del paso 4, los viajes del paso 6 (sin coordenadas de estadios) y los pasos 7 a 11: entrenador, planteamiento y rotaciones probables; rendimiento ante rivales parecidos; importancia del partido y de cada competición; mejores terceros; y la medición de qué aporta cada circunstancia. El detalle, en el documento del proyecto `claude/REVISION_EJE_2_QUE_SE_JUEGA_20261222.md`.

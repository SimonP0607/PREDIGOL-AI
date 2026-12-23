# IA-504, IA-505, IA-515 e IA-517 · Segundo eje: qué se juega en cada partido

**Estado (23-dic-2026): los pasos 1 a 3 del orden que aprobó el dueño, desplegados; el paso 4 (IA-517), en su primera parte. Sin interruptor, sin migración y sin gasto de Claude: todo lo escribe el código.**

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

### Qué falta del paso 4

- Las combinaciones con el otro partido del grupo en la última jornada («si gana y el otro empata…»).
- Las plazas internacionales y los playoffs sueltos, con su nombre.
- La tabla en la crónica de las nueve competiciones que calcula PrediGol.

## Lo que falta del eje

Lo que queda del paso 4 y los pasos 5 a 11: rival directo dentro de la misma zona; calendario (descanso, carga, rachas de local o visitante, próximo partido y viajes); entrenador y rotaciones probables; rendimiento ante rivales parecidos; importancia del partido; mejores terceros; y la medición de qué aporta cada circunstancia. El detalle, en el documento del proyecto `claude/REVISION_EJE_2_QUE_SE_JUEGA_20261222.md`.
